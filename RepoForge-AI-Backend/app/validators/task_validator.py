
import json
import re

from pathlib import Path

from git import Repo, InvalidGitRepositoryError

from app.repository.clone import APPROVED_REPOSITORIES

from app.repository.baseline import (
    require_validated_baseline,
    BaselineError
)


BASE_DIR = Path(__file__).resolve().parents[2]

WORKSPACE_DIR = BASE_DIR / "workspace"

GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

TASK_ID_PATTERN = re.compile(r"^task-\d{2}$")

REPOSITORY_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")

SHA_PATTERN = re.compile(r"^[a-fA-F0-9]{40}$")


class TaskValidationError(Exception):
    pass


def validate_repository_id(repository_id: str):

    if (
        not isinstance(repository_id, str)
        or not REPOSITORY_ID_PATTERN.fullmatch(repository_id)
        or repository_id not in APPROVED_REPOSITORIES
    ):

        raise TaskValidationError(
            "Repository is not approved or repository ID is invalid."
        )


def get_safe_task_directory(repository_id: str, task_id: str):

    validate_repository_id(repository_id)

    if not TASK_ID_PATTERN.fullmatch(task_id or ""):

        raise TaskValidationError(
            "Invalid task ID."
        )

    task_directory = (
        GENERATED_TASKS_DIR /
        repository_id /
        task_id
    )

    try:

        task_directory.resolve().relative_to(
            GENERATED_TASKS_DIR.resolve()
        )

    except ValueError as exc:

        raise TaskValidationError(
            "Invalid task directory."
        ) from exc

    if task_directory.is_symlink():

        raise TaskValidationError(
            "Task directory cannot be a symbolic link."
        )

    return task_directory


def load_json_file(file_path: Path, description: str):

    if file_path.is_symlink():

        raise TaskValidationError(
            f"{description} cannot be a symbolic link."
        )

    if not file_path.is_file():

        raise TaskValidationError(
            f"{description} not found."
        )

    try:

        data = json.loads(
            file_path.read_text(
                encoding="utf-8"
            )
        )

        return data

    except (json.JSONDecodeError, OSError) as exc:

        raise TaskValidationError(
            f"Unable to read {description}: {exc}"
        ) from exc


def validate_repository(
    repository_id: str,
    expected_commit: str
):

    validate_repository_id(repository_id)

    if not SHA_PATTERN.fullmatch(expected_commit or ""):

        raise TaskValidationError(
            "Invalid expected commit SHA."
        )

    try:

        baseline = require_validated_baseline(
            repository_id
        )

    except BaselineError as exc:

        raise TaskValidationError(
            f"Repository baseline validation failed: {exc}"
        ) from exc

    baseline_sha = baseline.get("commit_sha")

    if baseline_sha.lower() != expected_commit.lower():

        raise TaskValidationError(
            "Task commit SHA does not match the validated baseline."
        )

    repository_path = WORKSPACE_DIR / repository_id

    if repository_path.is_symlink():

        raise TaskValidationError(
            "Repository path cannot be a symbolic link."
        )

    if not repository_path.is_dir():

        raise TaskValidationError(
            "Repository does not exist."
        )

    try:

        repo = Repo(repository_path)

        if repo.bare:

            raise TaskValidationError(
                "Repository is empty."
            )

        repository_info = APPROVED_REPOSITORIES[
            repository_id
        ]

        if "origin" not in repo.remotes:

            raise TaskValidationError(
                "Repository origin remote is missing."
            )

        actual_url = (
            repo.remotes.origin.url
            .strip()
            .rstrip("/")
            .removesuffix(".git")
            .lower()
        )

        expected_url = (
            repository_info["url"]
            .strip()
            .rstrip("/")
            .removesuffix(".git")
            .lower()
        )

        if actual_url != expected_url:

            raise TaskValidationError(
                "Repository remote URL does not match approved repository."
            )

        actual_commit = repo.head.commit.hexsha

        if actual_commit.lower() != expected_commit.lower():

            raise TaskValidationError(
                "Repository commit does not match the expected baseline."
            )

        if repo.is_dirty(untracked_files=True):

            raise TaskValidationError(
                "Repository contains uncommitted changes."
            )

        return {
            "repository_id": repository_id,
            "commit_sha": actual_commit,
            "baseline_status": "passed",
            "status": "passed"
        }

    except TaskValidationError:
        raise

    except InvalidGitRepositoryError as exc:

        raise TaskValidationError(
            "Invalid Git repository."
        ) from exc

    except Exception as exc:

        raise TaskValidationError(
            f"Repository validation failed: {exc}"
        ) from exc


def load_task(repository_id: str, task_id: str):

    validate_repository_id(repository_id)

    if not TASK_ID_PATTERN.fullmatch(task_id or ""):

        raise TaskValidationError(
            "Invalid task ID."
        )

    task_file = (
        GENERATED_TASKS_DIR /
        f"{repository_id}_tasks.json"
    )

    data = load_json_file(
        task_file,
        "Generated tasks file"
    )

    if isinstance(data, dict):

        if data.get("repository_id") != repository_id:

            raise TaskValidationError(
                "Repository ID mismatch."
            )

        tasks = data.get("tasks", [])

        commit_sha = data.get("commit_sha")

    elif isinstance(data, list):

        tasks = data

        commit_sha = None

    else:

        raise TaskValidationError(
            "Invalid task data format."
        )

    if not isinstance(tasks, list):

        raise TaskValidationError(
            "Tasks must be a list."
        )

    matching_tasks = [
        task
        for task in tasks
        if isinstance(task, dict)
        and task.get("task_id") == task_id
    ]

    if len(matching_tasks) != 1:

        raise TaskValidationError(
            "Task not found or duplicate task IDs detected."
        )

    task = matching_tasks[0]

    if task.get("repository_id") != repository_id:

        raise TaskValidationError(
            "Task repository ID mismatch."
        )

    if commit_sha and task.get("commit_sha") != commit_sha:

        raise TaskValidationError(
            "Task commit SHA mismatch."
        )

    return task


def validate_task_structure(task: dict):

    required_fields = [
        "task_id",
        "repository_id",
        "title",
        "description",
        "goal",
        "requirements",
        "acceptance_criteria",
        "commit_sha"
    ]

    missing_fields = [
        field
        for field in required_fields
        if field not in task or task[field] is None
    ]

    if missing_fields:

        raise TaskValidationError(
            f"Missing task fields: {', '.join(missing_fields)}"
        )

    for field in [
        "title",
        "description",
        "goal"
    ]:

        if (
            not isinstance(task[field], str)
            or not task[field].strip()
        ):

            raise TaskValidationError(
                f"Task field '{field}' must be a non-empty string."
            )

    for field in [
        "requirements",
        "acceptance_criteria"
    ]:

        if (
            not isinstance(task[field], list)
            or len(task[field]) < 2
            or not all(
                isinstance(item, str) and item.strip()
                for item in task[field]
            )
        ):

            raise TaskValidationError(
                f"Task field '{field}' must contain at least two non-empty strings."
            )

    if not SHA_PATTERN.fullmatch(task["commit_sha"]):

        raise TaskValidationError(
            "Task has an invalid commit SHA."
        )

    if not TASK_ID_PATTERN.fullmatch(task["task_id"]):

        raise TaskValidationError(
            "Task has an invalid task ID."
        )

    return {
        "status": "passed",
        "message": "Task structure is valid."
    }


def validate_solution(
    repository_id: str,
    task_id: str,
    expected_commit: str
):

    task_directory = get_safe_task_directory(
        repository_id,
        task_id
    )

    solution_dir = task_directory / "solution"

    if solution_dir.is_symlink():

        raise TaskValidationError(
            "Solution directory cannot be a symbolic link."
        )

    patch_file = solution_dir / "solution.patch"

    metadata_file = solution_dir / "metadata.json"

    if not patch_file.is_file() or patch_file.is_symlink():

        raise TaskValidationError(
            "Solution patch not found."
        )

    if not metadata_file.is_file() or metadata_file.is_symlink():

        raise TaskValidationError(
            "Solution metadata not found."
        )

    if patch_file.stat().st_size == 0:

        raise TaskValidationError(
            "Solution patch is empty."
        )

    if patch_file.stat().st_size > 2 * 1024 * 1024:

        raise TaskValidationError(
            "Solution patch is too large."
        )

    try:

        patch_content = patch_file.read_text(
            encoding="utf-8"
        )

    except (OSError, UnicodeDecodeError) as exc:

        raise TaskValidationError(
            "Unable to read solution patch."
        ) from exc

    if "diff --git " not in patch_content:

        raise TaskValidationError(
            "Invalid Git patch format."
        )

    metadata = load_json_file(
        metadata_file,
        "Solution metadata"
    )

    if not isinstance(metadata, dict):

        raise TaskValidationError(
            "Solution metadata must be an object."
        )

    if metadata.get("repository_id") != repository_id:

        raise TaskValidationError(
            "Solution repository ID mismatch."
        )

    if metadata.get("task_id") != task_id:

        raise TaskValidationError(
            "Solution task ID mismatch."
        )

    if metadata.get("commit_sha") != expected_commit:

        raise TaskValidationError(
            "Solution commit SHA does not match the baseline."
        )

    return {
        "status": "passed",
        "message": "Solution structure and metadata are valid."
    }


def validate_test_files(
    repository_id: str,
    task_id: str,
    expected_commit: str
):

    task_directory = get_safe_task_directory(
        repository_id,
        task_id
    )

    tests_dir = task_directory / "tests"

    if tests_dir.is_symlink():

        raise TaskValidationError(
            "Tests directory cannot be a symbolic link."
        )

    required_files = [
        "test_feature.py",
        "test_regression.py",
        "fail_to_pass.json",
        "pass_to_pass.json",
        "metadata.json"
    ]

    for filename in required_files:

        file_path = tests_dir / filename

        if not file_path.is_file() or file_path.is_symlink():

            raise TaskValidationError(
                f"Required test file missing: {filename}"
            )

        if file_path.stat().st_size == 0:

            raise TaskValidationError(
                f"Test file is empty: {filename}"
            )

    metadata = load_json_file(
        tests_dir / "metadata.json",
        "Test metadata"
    )

    fail_to_pass = load_json_file(
        tests_dir / "fail_to_pass.json",
        "Fail-to-pass configuration"
    )

    pass_to_pass = load_json_file(
        tests_dir / "pass_to_pass.json",
        "Pass-to-pass configuration"
    )

    if not isinstance(metadata, dict):

        raise TaskValidationError(
            "Invalid test metadata structure."
        )

    if metadata.get("repository_id") != repository_id:

        raise TaskValidationError(
            "Test repository ID mismatch."
        )

    if metadata.get("task_id") != task_id:

        raise TaskValidationError(
            "Test task ID mismatch."
        )

    if metadata.get("commit_sha") != expected_commit:

        raise TaskValidationError(
            "Test commit SHA does not match the baseline."
        )

    if (
        not isinstance(fail_to_pass, dict)
        or not isinstance(fail_to_pass.get("tests"), list)
        or not fail_to_pass["tests"]
    ):

        raise TaskValidationError(
            "Invalid or empty fail_to_pass.json."
        )

    if (
        not isinstance(pass_to_pass, dict)
        or not isinstance(pass_to_pass.get("tests"), list)
        or not pass_to_pass["tests"]
    ):

        raise TaskValidationError(
            "Invalid or empty pass_to_pass.json."
        )

    return {
        "status": "passed",
        "feature_test_count": len(
            fail_to_pass["tests"]
        ),
        "regression_test_count": len(
            pass_to_pass["tests"]
        )
    }


def validate_task_package(
    repository_id: str,
    task_id: str
):

    task = load_task(
        repository_id,
        task_id
    )

    task_result = validate_task_structure(
        task
    )

    repository_result = validate_repository(
        repository_id,
        task["commit_sha"]
    )

    solution_result = validate_solution(
        repository_id,
        task_id,
        task["commit_sha"]
    )

    tests_result = validate_test_files(
        repository_id,
        task_id,
        task["commit_sha"]
    )

    return {
        "repository_id": repository_id,
        "task_id": task_id,
        "overall_status": "pending_execution",
        "validation": {
            "repository": repository_result,
            "task": task_result,
            "solution": solution_result,
            "tests": tests_result
        },
        "execution_status": "not_run",
        "message": (
            "Structural validation passed. "
            "Actual feature and regression test execution is still pending."
        )
    }