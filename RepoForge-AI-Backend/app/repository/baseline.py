
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time

from datetime import datetime, timezone
from pathlib import Path

from git import Repo, InvalidGitRepositoryError

from app.repository.clone import APPROVED_REPOSITORIES


BASE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = BASE_DIR / "workspace"
BASELINE_DIR = WORKSPACE_DIR / "baselines"

BASELINE_DOCKER_IMAGE = os.getenv(
    "REPOFORGE_BASELINE_IMAGE",
    "repoforge-baseline-python:latest"
)

BASELINE_TIMEOUT = 900

_baseline_lock = threading.RLock()

SHA_PATTERN = re.compile(r"^[a-fA-F0-9]{40}$")

ALLOWED_VALIDATION_STATUSES = {
    "pending_validation",
    "passed",
    "failed"
}


class BaselineError(Exception):
    pass


def current_time():

    return datetime.now(timezone.utc).isoformat()


def normalize_url(url: str):

    if not isinstance(url, str):
        return ""

    return (
        url.strip()
        .rstrip("/")
        .removesuffix(".git")
        .lower()
    )


def validate_repository_id(repository_id: str):

    if (
        not isinstance(repository_id, str)
        or repository_id not in APPROVED_REPOSITORIES
    ):

        raise BaselineError(
            "Repository is not approved."
        )


def get_repository_path(repository_id: str) -> Path:

    validate_repository_id(repository_id)

    repository_path = WORKSPACE_DIR / repository_id

    if repository_path.is_symlink():

        raise BaselineError(
            "Repository path cannot be a symbolic link."
        )

    try:

        repository_path.resolve().relative_to(
            WORKSPACE_DIR.resolve()
        )

    except ValueError as exc:

        raise BaselineError(
            "Invalid repository path."
        ) from exc

    if not repository_path.is_dir():

        raise BaselineError(
            "Repository is not cloned. Clone it before pinning the baseline."
        )

    return repository_path


def get_baseline_file(repository_id: str) -> Path:

    validate_repository_id(repository_id)

    if BASELINE_DIR.is_symlink():

        raise BaselineError(
            "Baseline directory cannot be a symbolic link."
        )

    baseline_file = (
        BASELINE_DIR / f"{repository_id}_baseline.json"
    )

    if baseline_file.is_symlink():

        raise BaselineError(
            "Baseline file cannot be a symbolic link."
        )

    return baseline_file


def verify_repository(repository_id: str):

    repository_path = get_repository_path(repository_id)

    try:

        repo = Repo(repository_path)

        if repo.bare:

            raise BaselineError(
                "Repository is empty."
            )

        if repo.is_dirty(untracked_files=True):

            raise BaselineError(
                "Repository has uncommitted or untracked changes."
            )

        if "origin" not in repo.remotes:

            raise BaselineError(
                "Repository origin remote is missing."
            )

        repository_info = APPROVED_REPOSITORIES[
            repository_id
        ]

        expected_url = repository_info.get("url")

        if not expected_url:

            raise BaselineError(
                "Approved repository URL is not configured."
            )

        remote_url = repo.remotes.origin.url

        if normalize_url(remote_url) != normalize_url(expected_url):

            raise BaselineError(
                "Repository remote URL does not match the approved repository."
            )

        branch_name = (
            None
            if repo.head.is_detached
            else repo.active_branch.name
        )

        commit = repo.head.commit
        commit_sha = commit.hexsha

        if not SHA_PATTERN.fullmatch(commit_sha):

            raise BaselineError(
                "Invalid Git commit SHA."
            )

        return {
            "repo": repo,
            "repository_info": repository_info,
            "remote_url": remote_url,
            "commit": commit,
            "commit_sha": commit_sha,
            "branch": branch_name
        }

    except BaselineError:
        raise

    except InvalidGitRepositoryError as exc:

        raise BaselineError(
            "Invalid Git repository."
        ) from exc

    except Exception as exc:

        raise BaselineError(
            f"Could not verify repository: {exc}"
        ) from exc


def save_baseline(repository_id: str, baseline_data: dict):

    BASELINE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if BASELINE_DIR.is_symlink():

        raise BaselineError(
            "Baseline directory cannot be a symbolic link."
        )

    baseline_file = get_baseline_file(repository_id)

    temporary_file = baseline_file.with_suffix(".tmp")

    try:

        with temporary_file.open(
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                baseline_data,
                file,
                indent=4,
                ensure_ascii=False
            )

            file.flush()
            os.fsync(file.fileno())

        temporary_file.replace(baseline_file)

        return baseline_file

    except Exception as exc:

        if temporary_file.exists():
            temporary_file.unlink()

        raise BaselineError(
            f"Unable to save baseline metadata: {exc}"
        ) from exc


def pin_repository_baseline(repository_id: str) -> dict:

    validate_repository_id(repository_id)

    with _baseline_lock:

        verified = verify_repository(repository_id)

        repository_info = verified["repository_info"]
        commit = verified["commit"]

        baseline_data = {
            "repository_id": repository_id,
            "repository_name": repository_info.get(
                "name",
                repository_id
            ),
            "remote_url": verified["remote_url"],
            "commit_sha": verified["commit_sha"],
            "commit_short_sha": verified["commit_sha"][:12],
            "commit_message": commit.message.strip(),
            "commit_author": str(commit.author),
            "commit_date": commit.committed_datetime.isoformat(),
            "branch": verified["branch"],
            "pinned_at": current_time(),
            "baseline_validation_status": "pending_validation",
            "baseline_validation_details": None,
            "validated_at": None
        }

        baseline_file = save_baseline(
            repository_id,
            baseline_data
        )

        return {
            "message": "Repository baseline recorded successfully.",
            "baseline": baseline_data,
            "baseline_file": str(baseline_file)
        }


def get_repository_baseline(repository_id: str) -> dict:

    baseline_file = get_baseline_file(repository_id)

    if not baseline_file.is_file():

        raise BaselineError(
            "Baseline has not been recorded yet."
        )

    with _baseline_lock:

        try:

            with baseline_file.open(
                "r",
                encoding="utf-8"
            ) as file:

                baseline_data = json.load(file)

            if not isinstance(baseline_data, dict):

                raise BaselineError(
                    "Invalid baseline metadata format."
                )

            if baseline_data.get("repository_id") != repository_id:

                raise BaselineError(
                    "Baseline repository identity mismatch."
                )

            commit_sha = baseline_data.get("commit_sha")

            if (
                not isinstance(commit_sha, str)
                or not SHA_PATTERN.fullmatch(commit_sha)
            ):

                raise BaselineError(
                    "Baseline commit SHA is invalid."
                )

            expected_url = APPROVED_REPOSITORIES[
                repository_id
            ].get("url")

            recorded_url = baseline_data.get("remote_url")

            if (
                not expected_url
                or normalize_url(recorded_url)
                != normalize_url(expected_url)
            ):

                raise BaselineError(
                    "Baseline remote URL does not match the approved repository."
                )

            status = baseline_data.get(
                "baseline_validation_status"
            )

            if status not in ALLOWED_VALIDATION_STATUSES:

                raise BaselineError(
                    "Invalid baseline validation status."
                )

            return baseline_data

        except BaselineError:
            raise

        except json.JSONDecodeError as exc:

            raise BaselineError(
                "Baseline metadata file is invalid."
            ) from exc

        except OSError as exc:

            raise BaselineError(
                f"Unable to read baseline metadata: {exc}"
            ) from exc


def _record_validation_result(
    repository_id: str,
    status: str,
    details: dict
):

    with _baseline_lock:

        baseline_data = get_repository_baseline(
            repository_id
        )

        verified = verify_repository(repository_id)

        if verified["commit_sha"] != baseline_data["commit_sha"]:

            raise BaselineError(
                "Repository commit changed after baseline pinning."
            )

        baseline_data["baseline_validation_status"] = status
        baseline_data["baseline_validation_details"] = details
        baseline_data["validated_at"] = current_time()

        save_baseline(
            repository_id,
            baseline_data
        )

        return baseline_data


def update_baseline_validation(
    repository_id: str,
    status: str,
    details: dict = None
):

    validate_repository_id(repository_id)

    if status == "passed":

        raise BaselineError(
            "Passed status can only be recorded by actual baseline test execution."
        )

    if status != "failed":

        raise BaselineError(
            "Only failed status can be manually recorded."
        )

    if details is not None and not isinstance(details, dict):

        raise BaselineError(
            "Validation details must be a dictionary."
        )

    baseline_data = _record_validation_result(
        repository_id,
        "failed",
        details or {
            "reason": "Validation marked as failed."
        }
    )

    return {
        "message": "Baseline validation marked as failed.",
        "repository_id": repository_id,
        "status": baseline_data["baseline_validation_status"]
    }


def check_docker_image():

    try:

        result = subprocess.run(
            [
                "docker",
                "image",
                "inspect",
                BASELINE_DOCKER_IMAGE
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False
        )

    except FileNotFoundError as exc:

        raise BaselineError(
            "Docker CLI was not found."
        ) from exc

    except subprocess.TimeoutExpired as exc:

        raise BaselineError(
            "Docker image inspection timed out."
        ) from exc

    if result.returncode != 0:

        raise BaselineError(
            "Baseline Docker image is unavailable. "
            "Configure REPOFORGE_BASELINE_IMAGE with an image "
            "containing Python and pytest."
        )


def check_repository_symlinks(repository_path: Path):

    for root, directories, files in os.walk(
        repository_path,
        followlinks=False
    ):

        for name in directories + files:

            item = Path(root) / name

            if item.is_symlink():

                raise BaselineError(
                    "Repository contains symbolic links. "
                    "Baseline validation stopped for safety."
                )


def create_isolated_repository(repository_id: str, temp_directory: str):

    source_path = get_repository_path(repository_id)

    check_repository_symlinks(source_path)

    destination_path = Path(temp_directory) / "repository"

    ignored_items = shutil.ignore_patterns(
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        "node_modules",
        ".mypy_cache",
        ".ruff_cache"
    )

    try:

        shutil.copytree(
            source_path,
            destination_path,
            ignore=ignored_items,
            symlinks=False
        )

    except Exception as exc:

        raise BaselineError(
            f"Unable to prepare isolated repository: {exc}"
        ) from exc

    return destination_path


def run_baseline_validation(repository_id: str) -> dict:

    validate_repository_id(repository_id)

    with _baseline_lock:

        baseline_data = get_repository_baseline(
            repository_id
        )

        if (
            baseline_data["baseline_validation_status"]
            == "passed"
        ):

            raise BaselineError(
                "Baseline has already passed validation."
            )

        verified = verify_repository(repository_id)

        if verified["commit_sha"] != baseline_data["commit_sha"]:

            raise BaselineError(
                "Repository commit does not match the pinned baseline."
            )

        language = (
            APPROVED_REPOSITORIES[repository_id]
            .get("language", "")
            .lower()
        )

        if language != "python":

            raise BaselineError(
                "This baseline runner currently supports Python repositories only."
            )

        check_docker_image()

        started_at = current_time()
        start_clock = time.monotonic()

        with tempfile.TemporaryDirectory(
            prefix="repoforge_baseline_",
            dir=str(WORKSPACE_DIR)
        ) as temporary_directory:

            isolated_path = create_isolated_repository(
                repository_id,
                temporary_directory
            )

            command = [
                "docker",
                "run",
                "--rm",
                "--network",
                "none",
                "--memory",
                "1g",
                "--cpus",
                "2",
                "--pids-limit",
                "256",
                "--read-only",
                "--security-opt",
                "no-new-privileges:true",
                "--cap-drop",
                "ALL",
                "--tmpfs",
                "/tmp:rw,nosuid,size=256m",
                "--mount",
                (
                    "type=bind,source="
                    + str(isolated_path.resolve())
                    + ",target=/workspace/repository,readonly"
                ),
                "--workdir",
                "/workspace/repository",
                "--env",
                "PYTHONDONTWRITEBYTECODE=1",
                "--env",
                "PYTHONUNBUFFERED=1",
                "--env",
                "HOME=/tmp",
                "--env",
                "PYTHONPATH=/workspace/repository/src:/workspace/repository",
                "--entrypoint",
                "python",
                BASELINE_DOCKER_IMAGE,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider"
            ]

            try:

                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=BASELINE_TIMEOUT,
                    check=False
                )

            except FileNotFoundError as exc:

                raise BaselineError(
                    "Docker CLI was not found."
                ) from exc

            except subprocess.TimeoutExpired as exc:

                duration = round(
                    time.monotonic() - start_clock,
                    2
                )

                details = {
                    "started_at": started_at,
                    "finished_at": current_time(),
                    "duration_seconds": duration,
                    "timed_out": True,
                    "timeout_seconds": BASELINE_TIMEOUT,
                    "test_command": "python -m pytest -q",
                    "output": "Baseline test execution timed out."
                }

                _record_validation_result(
                    repository_id,
                    "failed",
                    details
                )

                return {
                    "message": "Baseline validation failed because execution timed out.",
                    "repository_id": repository_id,
                    "status": "failed",
                    "details": details
                }

            except Exception as exc:

                raise BaselineError(
                    f"Unable to execute Docker validation: {exc}"
                ) from exc

            duration = round(
                time.monotonic() - start_clock,
                2
            )

            output = (
                (result.stdout or "")
                + "\n"
                + (result.stderr or "")
            )[-12000:]

            if result.returncode in {125, 126, 127}:

                raise BaselineError(
                    "Docker could not execute the baseline test container. "
                    + output[-2000:]
                )

            status = (
                "passed"
                if result.returncode == 0
                else "failed"
            )

            details = {
                "started_at": started_at,
                "finished_at": current_time(),
                "duration_seconds": duration,
                "exit_code": result.returncode,
                "docker_image": BASELINE_DOCKER_IMAGE,
                "test_command": "python -m pytest -q",
                "network_disabled": True,
                "output": output
            }

            _record_validation_result(
                repository_id,
                status,
                details
            )

            return {
                "message": (
                    "Original repository tests passed."
                    if status == "passed"
                    else "Original repository tests failed."
                ),
                "repository_id": repository_id,
                "commit_sha": baseline_data["commit_sha"],
                "status": status,
                "details": details
            }


def require_validated_baseline(repository_id: str) -> dict:

    validate_repository_id(repository_id)

    with _baseline_lock:

        baseline_data = get_repository_baseline(
            repository_id
        )

        if baseline_data["baseline_validation_status"] != "passed":

            raise BaselineError(
                "Repository baseline has not passed validation. "
                "Task generation is blocked."
            )

        verified = verify_repository(repository_id)

        if verified["commit_sha"] != baseline_data["commit_sha"]:

            raise BaselineError(
                "Repository commit does not match the pinned baseline."
            )

        return baseline_data