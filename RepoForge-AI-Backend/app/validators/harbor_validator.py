
import json
import re
import tomllib
from pathlib import Path

from app.repository.clone import APPROVED_REPOSITORIES
from app.repository.baseline import require_validated_baseline, BaselineError


BASE_DIR = Path(__file__).resolve().parents[2]
GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

MAX_METADATA_SIZE = 2 * 1024 * 1024
MAX_INSTRUCTION_SIZE = 512 * 1024
MAX_SCRIPT_SIZE = 512 * 1024

REQUIRED_FILES = [
    "task.toml",
    "instruction.md",
    "environment/Dockerfile",
    "tests/test.sh",
    "tests/test_feature.py",
    "tests/test_regression.py",
    "tests/fail_to_pass.json",
    "tests/pass_to_pass.json",
    "solution/solve.sh",
    "solution/solution.patch",
    "package_manifest.json"
]


class HarborValidationError(Exception):
    pass


def validate_identifiers(repository_id: str, task_id: str):
    if (
        not isinstance(repository_id, str)
        or repository_id not in APPROVED_REPOSITORIES
    ):
        raise HarborValidationError("Repository is not approved.")

    if APPROVED_REPOSITORIES[repository_id].get("language") != "Python":
        raise HarborValidationError("Current Harbor validation pipeline supports Python repositories only.")

    if (
        not isinstance(task_id, str)
        or not re.fullmatch(r"task-\d{2}", task_id)
    ):
        raise HarborValidationError("Invalid task ID.")


def safe_path(base: Path, *parts: str, strict: bool = True) -> Path:
    if base.is_symlink():
        raise HarborValidationError("Base directory cannot be a symlink.")

    candidate = base.joinpath(*parts)
    current = base

    for part in parts:
        current = current / part
        if current.is_symlink():
            raise HarborValidationError(
                f"Symlink is not allowed: {current}"
            )

    try:
        resolved_base = base.resolve()
        resolved_candidate = candidate.resolve(strict=strict)
        resolved_candidate.relative_to(resolved_base)
    except (ValueError, OSError, RuntimeError) as exc:
        raise HarborValidationError("Invalid or missing package path.") from exc

    return resolved_candidate


def get_harbor_package(repository_id: str, task_id: str):
    validate_identifiers(repository_id, task_id)

    if GENERATED_TASKS_DIR.is_symlink():
        raise HarborValidationError(
            "Generated tasks directory cannot be a symlink."
        )

    package_dir = safe_path(
        GENERATED_TASKS_DIR,
        repository_id,
        task_id,
        "harbor_task"
    )

    if not package_dir.is_dir():
        raise HarborValidationError("Harbor package not found.")

    return package_dir


def get_safe_file(package_dir: Path, relative_path: str):
    path = safe_path(
        package_dir,
        *Path(relative_path).parts
    )

    if not path.is_file():
        raise HarborValidationError(
            f"Required file not found: {relative_path}"
        )

    return path


def validate_file_size(path: Path, maximum: int, label: str):
    size = path.stat().st_size

    if size == 0:
        raise HarborValidationError(f"{label} is empty.")

    if size > maximum:
        raise HarborValidationError(
            f"{label} exceeds the permitted size."
        )


def validate_required_files(package_dir: Path):
    results = {}

    for relative in REQUIRED_FILES:
        path = get_safe_file(package_dir, relative)

        maximum = (
            MAX_INSTRUCTION_SIZE
            if relative == "instruction.md"
            else MAX_SCRIPT_SIZE
            if relative.endswith(".sh")
            else MAX_METADATA_SIZE
        )

        validate_file_size(path, maximum, relative)
        results[relative] = "present"

    return {
        "status": "passed",
        "required_files": results
    }


def validate_task_toml(package_dir: Path):
    path = get_safe_file(package_dir, "task.toml")
    validate_file_size(path, MAX_METADATA_SIZE, "task.toml")

    try:
        with path.open("rb") as file:
            config = tomllib.load(file)
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise HarborValidationError("Invalid task.toml.") from exc

    if config.get("schema_version") != "1.0":
        raise HarborValidationError("Unsupported Harbor schema version.")

    task_section = config.get("task")
    metadata = config.get("metadata")

    if not isinstance(task_section, dict) or not isinstance(metadata, dict):
        raise HarborValidationError("task.toml is missing required sections.")

    for field in ("name", "description"):
        value = task_section.get(field)
        if not isinstance(value, str) or not value.strip():
            raise HarborValidationError(
                f"Task {field} is missing or invalid."
            )

    for field in ("repository_id", "task_id", "commit_sha"):
        if not isinstance(metadata.get(field), str) or not metadata[field]:
            raise HarborValidationError(
                f"Task metadata field is missing: {field}"
            )

    return {
        "status": "passed",
        "schema_version": config["schema_version"],
        "task_name": task_section["name"],
        "metadata": metadata
    }


def validate_instruction(package_dir: Path):
    path = get_safe_file(package_dir, "instruction.md")
    validate_file_size(path, MAX_INSTRUCTION_SIZE, "instruction.md")

    try:
        content = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError) as exc:
        raise HarborValidationError("Unable to read instruction.md.") from exc

    if len(content) < 30:
        raise HarborValidationError("Task instruction is too short.")

    return {
        "status": "passed",
        "instruction_length": len(content)
    }


def validate_dockerfile(package_dir: Path):
    path = get_safe_file(package_dir, "environment/Dockerfile")
    validate_file_size(path, MAX_SCRIPT_SIZE, "Dockerfile")

    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise HarborValidationError("Unable to read Dockerfile.") from exc

    if not re.search(r"(?m)^\s*FROM\s+\S+", content):
        raise HarborValidationError("Dockerfile is missing a valid FROM instruction.")

    return {
        "status": "passed",
        "base_image_declared": True
    }


def validate_test_scripts(package_dir: Path):
    test_script = get_safe_file(package_dir, "tests/test.sh")
    solve_script = get_safe_file(package_dir, "solution/solve.sh")

    for path in (test_script, solve_script):
        validate_file_size(
            path,
            MAX_SCRIPT_SIZE,
            str(path.relative_to(package_dir))
        )

    try:
        test_content = test_script.read_text(encoding="utf-8")
        solve_content = solve_script.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise HarborValidationError("Unable to read Harbor scripts.") from exc

    if "pytest" not in test_content:
        raise HarborValidationError(
            "Test script does not contain pytest execution."
        )

    if "git apply" not in solve_content:
        raise HarborValidationError(
            "Solve script does not contain patch application."
        )

    return {
        "status": "passed",
        "test_script": "tests/test.sh",
        "solve_script": "solution/solve.sh"
    }


def validate_test_metadata(package_dir: Path):
    results = {}

    for filename, expected_file in (
        ("fail_to_pass.json", "test_feature.py"),
        ("pass_to_pass.json", "test_regression.py")
    ):
        path = get_safe_file(package_dir, f"tests/{filename}")
        validate_file_size(path, MAX_METADATA_SIZE, filename)

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
            raise HarborValidationError(f"Invalid {filename}.") from exc

        if not isinstance(data, dict):
            raise HarborValidationError(f"{filename} must be a JSON object.")

        entries = data.get("tests")
        if not isinstance(entries, list) or not entries:
            raise HarborValidationError(f"{filename} contains no test entries.")

        if not any(
            isinstance(entry, dict) and entry.get("file") == expected_file
            for entry in entries
        ):
            raise HarborValidationError(
                f"{filename} does not reference {expected_file}."
            )

        results[filename] = {
            "status": "passed",
            "test_count": len(entries)
        }

    return results


def load_expected_task(repository_id: str, task_id: str):
    task_file = safe_path(
        GENERATED_TASKS_DIR,
        f"{repository_id}_tasks.json"
    )

    if not task_file.is_file():
        raise HarborValidationError("Generated task source file not found.")

    try:
        data = json.loads(task_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HarborValidationError("Generated task source file is invalid.") from exc

    if not isinstance(data, dict) or data.get("repository_id") != repository_id:
        raise HarborValidationError("Generated task source does not match repository.")

    tasks = data.get("tasks")
    if not isinstance(tasks, list):
        raise HarborValidationError("Generated tasks list is invalid.")

    matches = [
        task for task in tasks
        if isinstance(task, dict) and task.get("task_id") == task_id
    ]

    if len(matches) != 1:
        raise HarborValidationError("Task is missing or duplicated.")

    task = matches[0]
    sha = task.get("commit_sha")

    if not isinstance(sha, str) or not re.fullmatch(r"[a-fA-F0-9]{40}", sha):
        raise HarborValidationError("Task baseline SHA is invalid.")

    return task, sha


def validate_manifest(
    package_dir: Path,
    repository_id: str,
    task_id: str,
    expected_sha: str
):
    path = get_safe_file(package_dir, "package_manifest.json")
    validate_file_size(path, MAX_METADATA_SIZE, "package_manifest.json")

    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as exc:
        raise HarborValidationError("Invalid package manifest.") from exc

    if not isinstance(manifest, dict):
        raise HarborValidationError("Package manifest must be a JSON object.")

    if manifest.get("repository_id") != repository_id:
        raise HarborValidationError("Manifest repository ID does not match.")

    if manifest.get("task_id") != task_id:
        raise HarborValidationError("Manifest task ID does not match.")

    commit_sha = manifest.get("commit_sha")
    if (
        not isinstance(commit_sha, str)
        or not re.fullmatch(r"[a-fA-F0-9]{40}", commit_sha)
        or commit_sha.lower() != expected_sha.lower()
    ):
        raise HarborValidationError(
            "Manifest commit SHA does not match the task baseline."
        )

    return {
        "status": "passed",
        "repository_id": repository_id,
        "task_id": task_id,
        "commit_sha": commit_sha
    }


def validate_harbor_package(repository_id: str, task_id: str):
    package_dir = get_harbor_package(repository_id, task_id)

    try:
        baseline = require_validated_baseline(repository_id)
    except BaselineError as exc:
        raise HarborValidationError(
            f"Validated baseline is required: {exc}"
        ) from exc

    task, expected_sha = load_expected_task(repository_id, task_id)
    baseline_sha = baseline.get("commit_sha")

    if (
        not isinstance(baseline_sha, str)
        or baseline_sha.lower() != expected_sha.lower()
    ):
        raise HarborValidationError(
            "Task baseline does not match validated repository baseline."
        )

    files_result = validate_required_files(package_dir)
    toml_result = validate_task_toml(package_dir)
    instruction_result = validate_instruction(package_dir)
    dockerfile_result = validate_dockerfile(package_dir)
    scripts_result = validate_test_scripts(package_dir)
    metadata_result = validate_test_metadata(package_dir)
    manifest_result = validate_manifest(
        package_dir,
        repository_id,
        task_id,
        expected_sha
    )

    toml_metadata = toml_result["metadata"]
    if (
        toml_metadata.get("repository_id") != repository_id
        or toml_metadata.get("task_id") != task_id
        or str(toml_metadata.get("commit_sha", "")).lower() != expected_sha.lower()
    ):
        raise HarborValidationError("task.toml metadata does not match task baseline.")

    return {
        "repository_id": repository_id,
        "task_id": task_id,
        "package_path": str(package_dir.relative_to(BASE_DIR)),
        "overall_status": "pending_execution",
        "structural_validation": "passed",
        "execution_status": "not_run",
        "message": (
            "Package structure validation passed. "
            "Harbor NOP and Oracle execution is still pending."
        ),
        "validation": {
            "required_files": files_result,
            "task_configuration": toml_result,
            "instruction": instruction_result,
            "dockerfile": dockerfile_result,
            "test_scripts": scripts_result,
            "test_metadata": metadata_result,
            "manifest": manifest_result
        }
    }
