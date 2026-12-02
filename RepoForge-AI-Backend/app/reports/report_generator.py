
import json
import re
import tempfile

from datetime import datetime, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]

GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"
WORKSPACE_DIR = BASE_DIR / "workspace"

TASK_ID_PATTERN = re.compile(r"^task-\d{2}$")
REPOSITORY_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]{1,100}$")

MAX_JSON_SIZE = 2 * 1024 * 1024


class ReportGenerationError(Exception):
    pass


def validate_identifiers(repository_id: str, task_id: str):

    if not REPOSITORY_ID_PATTERN.fullmatch(repository_id or ""):
        raise ReportGenerationError("Invalid repository ID.")

    if not TASK_ID_PATTERN.fullmatch(task_id or ""):
        raise ReportGenerationError("Invalid task ID.")


def safe_path(base_dir: Path, *parts: str):

    if base_dir.is_symlink():
        raise ReportGenerationError(
            "Invalid source directory."
        )

    try:
        root = base_dir.resolve()

        target = base_dir.joinpath(*parts)

        current = base_dir

        for part in parts:
            current = current / part

            if current.is_symlink():
                raise ReportGenerationError(
                    "Symbolic links are not allowed."
                )

        resolved = target.resolve()

        resolved.relative_to(root)

        return resolved

    except ReportGenerationError:
        raise

    except (ValueError, OSError, RuntimeError):
        raise ReportGenerationError(
            "Invalid or unsafe file path."
        )


def load_json_file(file_path: Path):

    if not file_path.exists():
        return None

    if file_path.is_symlink() or not file_path.is_file():
        raise ReportGenerationError(
            f"Invalid report source file: {file_path.name}"
        )

    try:

        if file_path.stat().st_size > MAX_JSON_SIZE:
            raise ReportGenerationError(
                f"Source file is too large: {file_path.name}"
            )

        with file_path.open(
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

    except ReportGenerationError:
        raise

    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        raise ReportGenerationError(
            f"Unable to read JSON file: {file_path.name}"
        )

    if not isinstance(data, (dict, list)):
        raise ReportGenerationError(
            f"Invalid JSON structure: {file_path.name}"
        )

    return data


def load_task(repository_id: str, task_id: str):

    task_file = safe_path(
        GENERATED_TASKS_DIR,
        f"{repository_id}_tasks.json"
    )

    data = load_json_file(task_file)

    if data is None:
        raise ReportGenerationError(
            "Generated tasks file not found."
        )

    if isinstance(data, dict):

        if data.get("repository_id") != repository_id:
            raise ReportGenerationError(
                "Repository ID mismatch."
            )

        tasks = data.get("tasks", [])

        if not isinstance(tasks, list):
            raise ReportGenerationError(
                "Invalid tasks list."
            )

        commit_sha = data.get("commit_sha")

    else:

        tasks = data
        commit_sha = None

    matching_tasks = [
        task for task in tasks
        if isinstance(task, dict)
        and task.get("task_id") == task_id
    ]

    if len(matching_tasks) != 1:
        raise ReportGenerationError(
            "Task not found or duplicate task IDs detected."
        )

    task = matching_tasks[0]

    if task.get("repository_id") != repository_id:
        raise ReportGenerationError(
            "Task repository mismatch."
        )

    return task, commit_sha


def load_quality_report(repository_id: str, task_id: str):

    report_file = safe_path(
        GENERATED_TASKS_DIR,
        repository_id,
        "quality_report.json"
    )

    report = load_json_file(report_file)

    if not isinstance(report, dict):
        return None

    task_reports = report.get("task_reports", [])

    if not isinstance(task_reports, list):
        return report

    matching_reports = [
        item for item in task_reports
        if isinstance(item, dict)
        and item.get("task_id") == task_id
    ]

    return {
        "overall_status": report.get(
            "overall_status",
            "unknown"
        ),
        "total_tasks": report.get("total_tasks"),
        "task_report": (
            matching_reports[0]
            if matching_reports
            else None
        )
    }


def load_artifact_metadata(repository_id: str, task_id: str):

    task_dir = safe_path(
        GENERATED_TASKS_DIR,
        repository_id,
        task_id
    )

    solution_metadata_file = safe_path(
        task_dir,
        "solution",
        "metadata.json"
    )

    test_metadata_file = safe_path(
        task_dir,
        "tests",
        "metadata.json"
    )

    harbor_manifest_file = safe_path(
        task_dir,
        "harbor_task",
        "package_manifest.json"
    )

    solution_metadata = load_json_file(
        solution_metadata_file
    )

    test_metadata = load_json_file(
        test_metadata_file
    )

    harbor_manifest = load_json_file(
        harbor_manifest_file
    )

    return {
        "solution": solution_metadata,
        "tests": test_metadata,
        "harbor_package": harbor_manifest
    }


def load_baseline(repository_id: str):

    baseline_file = safe_path(
        WORKSPACE_DIR,
        "baselines",
        f"{repository_id}_baseline.json"
    )

    baseline_data = load_json_file(baseline_file)

    if baseline_data is None:
        return {
            "status": "not_available"
        }

    if not isinstance(baseline_data, dict):
        raise ReportGenerationError(
            "Invalid baseline information."
        )

    return baseline_data


def save_report(output_dir: Path, report: dict):

    if output_dir.is_symlink():
        raise ReportGenerationError(
            "Invalid report output directory."
        )

    try:

        output_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        if output_dir.is_symlink() or not output_dir.is_dir():
            raise ReportGenerationError(
                "Invalid report output directory."
            )

        output_file = output_dir / "report.json"

        if output_file.is_symlink():
            raise ReportGenerationError(
                "Report output cannot be a symbolic link."
            )

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_dir,
            prefix="report_",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_file = Path(file.name)

            json.dump(
                report,
                file,
                indent=4,
                ensure_ascii=False
            )

            file.flush()

        temporary_file.replace(output_file)

        return output_file

    except ReportGenerationError:
        raise

    except OSError as exc:

        if "temporary_file" in locals():
            temporary_file.unlink(missing_ok=True)

        raise ReportGenerationError(
            f"Unable to save project report: {exc}"
        ) from exc


def build_project_report(repository_id: str, task_id: str):

    validate_identifiers(
        repository_id,
        task_id
    )

    task, commit_sha = load_task(
        repository_id,
        task_id
    )

    quality_report = load_quality_report(
        repository_id,
        task_id
    )

    artifacts = load_artifact_metadata(
        repository_id,
        task_id
    )

    baseline_data = load_baseline(repository_id)

    report = {

        "report_id": f"{repository_id}-{task_id}",

        "repository_id": repository_id,

        "task_id": task_id,

        "generated_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "project": {

            "repository_id": repository_id,

            "commit_sha": (
                commit_sha
                or task.get("commit_sha")
            ),

            "task_title": task.get("title"),

            "description": task.get("description"),

            "goal": task.get("goal")
        },

        "baseline": baseline_data,

        "quality_evaluation": quality_report,

        "artifacts": artifacts,

        "execution_status": {

            "feature_tests": "not_run",

            "regression_tests": "not_run",

            "harbor_nop": "not_run",

            "harbor_oracle": "not_run"
        },

        "overall_status": "pending_final_validation"
    }

    output_dir = safe_path(
        GENERATED_TASKS_DIR,
        repository_id,
        task_id
    )

    output_file = save_report(
        output_dir,
        report
    )

    return {

        "message": "Project report generated successfully",

        "report_id": report["report_id"],

        "report_path": str(
            output_file.relative_to(BASE_DIR)
        ),

        "report": report
    }