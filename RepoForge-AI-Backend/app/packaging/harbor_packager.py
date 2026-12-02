
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from git import Repo, InvalidGitRepositoryError

from app.repository.clone import APPROVED_REPOSITORIES
from app.repository.baseline import require_validated_baseline, BaselineError


BASE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = BASE_DIR / "workspace"
GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

MAX_JSON_SIZE = 2 * 1024 * 1024
MAX_PATCH_SIZE = 5 * 1024 * 1024
IGNORED_DIRS = {
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "node_modules", "dist", "build",
    ".tox", ".idea", ".vscode"
}


class HarborPackagingError(Exception):
    pass


def validate_identifiers(repository_id: str, task_id: str):
    if not isinstance(repository_id, str) or repository_id not in APPROVED_REPOSITORIES:
        raise HarborPackagingError("Repository is not approved.")
    if APPROVED_REPOSITORIES[repository_id].get("language") != "Python":
        raise HarborPackagingError(
            "Current Harbor packaging pipeline supports Python repositories only."
        )
    if not isinstance(task_id, str) or not re.fullmatch(r"task-\d{2}", task_id):
        raise HarborPackagingError("Invalid task ID.")


def safe_path(base: Path, *parts: str) -> Path:
    if base.is_symlink():
        raise HarborPackagingError(f"Unsafe symbolic-link directory: {base}")
    target = base.joinpath(*parts)
    try:
        target.resolve().relative_to(base.resolve())
    except (ValueError, OSError, RuntimeError) as exc:
        raise HarborPackagingError("Unsafe filesystem path.") from exc

    current = base
    for part in parts:
        current = current / part
        if current.is_symlink():
            raise HarborPackagingError(f"Symbolic link is not allowed: {current}")
    return target


def read_json(path: Path, label: str):
    if path.is_symlink() or not path.is_file():
        raise HarborPackagingError(f"{label} is missing or unsafe.")
    try:
        size = path.stat().st_size
        if size <= 0 or size > MAX_JSON_SIZE:
            raise HarborPackagingError(f"{label} has an invalid size.")
        return json.loads(path.read_text(encoding="utf-8"))
    except HarborPackagingError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HarborPackagingError(f"Unable to read {label}: {exc}") from exc


def load_task(repository_id: str, task_id: str):
    tasks_file = safe_path(GENERATED_TASKS_DIR, f"{repository_id}_tasks.json")
    data = read_json(tasks_file, "Generated tasks file")

    if not isinstance(data, dict) or data.get("repository_id") != repository_id:
        raise HarborPackagingError("Generated tasks file is invalid.")

    tasks = data.get("tasks")
    if not isinstance(tasks, list) or len(tasks) != 5:
        raise HarborPackagingError("Exactly five generated tasks are required.")

    matches = [
        item for item in tasks
        if isinstance(item, dict) and item.get("task_id") == task_id
    ]
    if len(matches) != 1:
        raise HarborPackagingError("Task not found or duplicate task IDs exist.")

    task = matches[0]
    if task.get("repository_id") != repository_id:
        raise HarborPackagingError("Task repository ID mismatch.")

    sha = task.get("commit_sha")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", sha):
        raise HarborPackagingError("Task contains an invalid commit SHA.")
    if data.get("commit_sha", "").lower() != sha.lower():
        raise HarborPackagingError("Task file commit SHA mismatch.")
    return task, sha


def verify_repository(repository_id: str, expected_sha: str):
    repository_info = APPROVED_REPOSITORIES[repository_id]
    repository_path = safe_path(WORKSPACE_DIR, repository_id)

    if not repository_path.is_dir():
        raise HarborPackagingError("Repository has not been cloned.")

    try:
        repo = Repo(repository_path)
        if repo.bare:
            raise HarborPackagingError("Repository is empty.")
        if repo.head.commit.hexsha.lower() != expected_sha.lower():
            raise HarborPackagingError("Repository commit does not match task baseline.")
        if repo.is_dirty(untracked_files=True):
            raise HarborPackagingError("Repository has local changes.")
        if "origin" not in repo.remotes:
            raise HarborPackagingError("Repository origin remote is missing.")

        actual_url = repo.remotes.origin.url.strip().rstrip("/").removesuffix(".git").lower()
        expected_url = repository_info["url"].strip().rstrip("/").removesuffix(".git").lower()
        if actual_url != expected_url:
            raise HarborPackagingError("Repository remote URL does not match approved repository.")
        return repository_path
    except HarborPackagingError:
        raise
    except (InvalidGitRepositoryError, OSError) as exc:
        raise HarborPackagingError(f"Unable to verify repository: {exc}") from exc


def validate_artifacts(task_dir: Path, repository_id: str, task_id: str, expected_sha: str):
    required = [
        "solution/solution.patch",
        "solution/metadata.json",
        "tests/test_feature.py",
        "tests/test_regression.py",
        "tests/fail_to_pass.json",
        "tests/pass_to_pass.json",
        "tests/metadata.json"
    ]

    for relative in required:
        path = safe_path(task_dir, *Path(relative).parts)
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise HarborPackagingError(f"Required generated artifact is missing: {relative}")
        limit = MAX_PATCH_SIZE if relative.endswith(".patch") else MAX_JSON_SIZE
        if path.stat().st_size > limit:
            raise HarborPackagingError(f"Generated artifact is too large: {relative}")

    patch = (task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    if "diff --git " not in patch:
        raise HarborPackagingError("Reference solution patch is invalid.")

    for relative, label in (
        ("solution/metadata.json", "Solution"),
        ("tests/metadata.json", "Test")
    ):
        metadata = read_json(task_dir / relative, f"{label} metadata")
        if not isinstance(metadata, dict):
            raise HarborPackagingError(f"{label} metadata must be an object.")
        if metadata.get("repository_id") != repository_id:
            raise HarborPackagingError(f"{label} metadata repository mismatch.")
        if metadata.get("task_id") != task_id:
            raise HarborPackagingError(f"{label} metadata task mismatch.")
        sha = metadata.get("commit_sha")
        if not isinstance(sha, str) or sha.lower() != expected_sha.lower():
            raise HarborPackagingError(f"{label} metadata baseline mismatch.")

    for relative, expected_file in (
        ("tests/fail_to_pass.json", "test_feature.py"),
        ("tests/pass_to_pass.json", "test_regression.py")
    ):
        config = read_json(task_dir / relative, relative)
        entries = config.get("tests") if isinstance(config, dict) else None
        if not isinstance(entries, list) or not entries:
            raise HarborPackagingError(f"{relative} has no test entries.")
        if not any(
            isinstance(entry, dict) and entry.get("file") == expected_file
            for entry in entries
        ):
            raise HarborPackagingError(f"{relative} does not reference {expected_file}.")


def reject_symlinks(root: Path):
    for current_root, directories, filenames in os.walk(root, followlinks=False):
        current = Path(current_root)
        for name in list(directories):
            child = current / name
            if child.is_symlink():
                raise HarborPackagingError(f"Repository contains a symlink: {child}")
            if name in IGNORED_DIRS:
                directories.remove(name)
        for name in filenames:
            child = current / name
            if child.is_symlink():
                raise HarborPackagingError(f"Repository contains a symlink: {child}")


def copy_repository(source: Path, destination: Path):
    reject_symlinks(source)

    def ignore(directory, names):
        return {
            name for name in names
            if name in IGNORED_DIRS or name.endswith(".pyc") or name == ".DS_Store"
        }

    shutil.copytree(source, destination, ignore=ignore, symlinks=False)


def make_instruction(task: dict, repository_id: str, task_id: str):
    def bullets(values):
        if not isinstance(values, list):
            return "- None specified"
        lines = [f"- {item.strip()}" for item in values if isinstance(item, str) and item.strip()]
        return "\n".join(lines) if lines else "- None specified"

    return f"""# {task.get('title', 'Feature task')}

## Repository
- Repository: `{repository_id}`
- Task: `{task_id}`
- Baseline commit: `{task.get('commit_sha')}`

## Problem context
{task.get('description', task.get('problem_context', ''))}

## Goal
{task.get('goal', '')}

## Requirements
{bullets(task.get('requirements', []))}

## Acceptance criteria
{bullets(task.get('acceptance_criteria', []))}

## Edge cases
{bullets(task.get('edge_cases', []))}

## Constraints
{bullets(task.get('constraints', []))}

Implement only the requested feature. Preserve existing behavior. The feature
and regression tests are supplied in the `tests` directory.
"""


def make_task_toml(task: dict, repository_id: str, task_id: str, sha: str):
    def q(value):
        return json.dumps(str(value), ensure_ascii=False)

    lines = [
        'schema_version = "1.0"',
        "",
        "[task]",
        f"name = {q(task.get('title', 'Feature task'))}",
        f"description = {q(task.get('description', task.get('problem_context', '')))}",
        "",
        "[metadata]",
        f"repository_id = {q(repository_id)}",
        f"task_id = {q(task_id)}",
        f"commit_sha = {q(sha)}",
        "",
        "[agent]",
        "timeout_sec = 1800",
        "",
        "[verifier]",
        "timeout_sec = 900",
        "",
        "[environment]",
        'dockerfile = "environment/Dockerfile"',
        'build_context = "."'
    ]
    return "\n".join(lines) + "\n"


def make_dockerfile():
    return """FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /workspace/repo

COPY environment/repo/ /workspace/repo/
COPY tests/ /tests/
COPY solution/ /solution/

RUN python -m pip install --no-cache-dir pytest \\
    && if [ -f pyproject.toml ]; then python -m pip install --no-cache-dir -e .; \\
       elif [ -f setup.py ]; then python -m pip install --no-cache-dir -e .; \\
       elif [ -f requirements.txt ]; then python -m pip install --no-cache-dir -r requirements.txt; \\
       fi

CMD ["/bin/sh"]
"""


def make_test_script():
    return """#!/bin/sh
set -eu
cd /workspace/repo
mkdir -p /logs/verifier
if python -m pytest -q /tests/test_feature.py /tests/test_regression.py; then
    printf '1.0\\n' > /logs/verifier/reward.txt
else
    printf '0.0\\n' > /logs/verifier/reward.txt
    exit 1
fi
"""


def make_solve_script():
    return """#!/bin/sh
set -eu
cd /workspace/repo
git apply --check /solution/solution.patch
git apply /solution/solution.patch
"""


def write_file(path: Path, content: str, executable: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        try:
            path.chmod(0o755)
        except OSError:
            pass


def build_package(staging: Path, task: dict, repository_id: str, task_id: str, sha: str, repo_path: Path, task_dir: Path):
    env_dir = staging / "environment"
    solution_dir = staging / "solution"
    tests_dir = staging / "tests"
    env_dir.mkdir(parents=True)
    solution_dir.mkdir()
    tests_dir.mkdir()

    copy_repository(repo_path, env_dir / "repo")

    for filename in (
        "test_feature.py",
        "test_regression.py",
        "fail_to_pass.json",
        "pass_to_pass.json"
    ):
        shutil.copy2(task_dir / "tests" / filename, tests_dir / filename)

    shutil.copy2(task_dir / "solution" / "solution.patch", solution_dir / "solution.patch")

    write_file(staging / "instruction.md", make_instruction(task, repository_id, task_id))
    write_file(staging / "task.toml", make_task_toml(task, repository_id, task_id, sha))
    write_file(env_dir / "Dockerfile", make_dockerfile())
    write_file(tests_dir / "test.sh", make_test_script(), executable=True)
    write_file(solution_dir / "solve.sh", make_solve_script(), executable=True)

    manifest = {
        "repository_id": repository_id,
        "task_id": task_id,
        "commit_sha": sha,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "package_format": "repoforge-harbor-0.25",
        "files": [
            "task.toml",
            "instruction.md",
            "environment/Dockerfile",
            "environment/repo",
            "tests/test.sh",
            "tests/test_feature.py",
            "tests/test_regression.py",
            "tests/fail_to_pass.json",
            "tests/pass_to_pass.json",
            "solution/solve.sh",
            "solution/solution.patch"
        ]
    }
    write_file(staging / "package_manifest.json", json.dumps(manifest, indent=4))


def package_task(repository_id: str, task_id: str):
    validate_identifiers(repository_id, task_id)

    if GENERATED_TASKS_DIR.is_symlink():
        raise HarborPackagingError("Generated tasks directory cannot be a symlink.")

    try:
        baseline = require_validated_baseline(repository_id)
    except BaselineError as exc:
        raise HarborPackagingError(f"Baseline validation is required: {exc}") from exc

    task, sha = load_task(repository_id, task_id)
    baseline_sha = baseline.get("commit_sha")
    if not isinstance(baseline_sha, str) or baseline_sha.lower() != sha.lower():
        raise HarborPackagingError("Task commit does not match validated baseline.")

    repo_path = verify_repository(repository_id, sha)
    task_dir = safe_path(GENERATED_TASKS_DIR, repository_id, task_id)
    task_dir.mkdir(parents=True, exist_ok=True)

    validate_artifacts(task_dir, repository_id, task_id, sha)

    target = task_dir / "harbor_task"
    if target.is_symlink():
        raise HarborPackagingError("Harbor package path cannot be a symlink.")

    staging = Path(tempfile.mkdtemp(prefix=".harbor_build_", dir=str(task_dir)))
    backup = task_dir / ".harbor_task_backup"

    try:
        build_package(staging, task, repository_id, task_id, sha, repo_path, task_dir)

        if backup.exists():
            if backup.is_symlink():
                raise HarborPackagingError("Package backup path is unsafe.")
            shutil.rmtree(backup)

        if target.exists():
            if not target.is_dir():
                raise HarborPackagingError("Existing package path is not a directory.")
            target.replace(backup)

        try:
            staging.replace(target)
        except OSError:
            if backup.exists() and not target.exists():
                backup.replace(target)
            raise

        if backup.exists():
            shutil.rmtree(backup)

    except HarborPackagingError:
        raise
    except Exception as exc:
        raise HarborPackagingError(f"Harbor packaging failed: {exc}") from exc
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)

    return {
        "repository_id": repository_id,
        "task_id": task_id,
        "commit_sha": sha,
        "package_path": str(target.relative_to(BASE_DIR)),
        "status": "created",
        "execution_status": "not_run",
        "message": "Package created. Harbor NOP and Oracle execution remain pending."
    }
