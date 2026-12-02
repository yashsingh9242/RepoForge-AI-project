
import json
import re

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.generators.solution_generator import (
    generate_reference_solution,
    SolutionGenerationError
)

from app.generators.task_quality import (
    load_tasks,
    TaskQualityError
)

from app.repository.clone import APPROVED_REPOSITORIES

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


BASE_DIR = Path(__file__).resolve().parents[2]
GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

MAX_METADATA_SIZE = 2 * 1024 * 1024
MAX_PATCH_SIZE = 5 * 1024 * 1024

router = APIRouter(
    prefix="/api/solutions",
    tags=["Reference Solutions"]
)


class SolutionRequest(BaseModel):

    repository_id: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )

    task_id: str = Field(
        min_length=7,
        max_length=7,
        pattern=r"^task-\d{2}$"
    )


def validate_identifiers(repository_id: str, task_id: str):

    if repository_id not in APPROVED_REPOSITORIES:
        raise ValueError("Repository is not approved.")

    if not re.fullmatch(
        r"task-\d{2}",
        task_id or ""
    ):
        raise ValueError("Invalid task ID.")


def get_safe_path(*parts: str):

    if GENERATED_TASKS_DIR.is_symlink():
        raise ValueError("Invalid generated tasks directory.")

    try:

        root = GENERATED_TASKS_DIR.resolve()

        current = GENERATED_TASKS_DIR

        for part in parts:
            current = current / part

            if current.is_symlink():
                raise ValueError(
                    "Symbolic links are not allowed."
                )

        resolved = current.resolve()

        resolved.relative_to(root)

        return resolved

    except ValueError:
        raise

    except (OSError, RuntimeError):
        raise ValueError("Invalid solution file path.")


def get_quality_approved_task(repository_id: str, task_id: str):

    validate_identifiers(repository_id, task_id)

    tasks = load_tasks(repository_id)

    task = next(
        (
            item for item in tasks
            if isinstance(item, dict)
            and item.get("task_id") == task_id
        ),
        None
    )

    if task is None:
        raise ValueError("Task not found.")

    quality_file = get_safe_path(
        repository_id,
        "quality_report.json"
    )

    if not quality_file.is_file():
        raise ValueError(
            "Quality evaluation is required before solution generation."
        )

    try:

        if quality_file.stat().st_size > MAX_METADATA_SIZE:
            raise ValueError("Quality report is too large.")

        report = json.loads(
            quality_file.read_text(encoding="utf-8")
        )

    except ValueError:
        raise

    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError("Quality report could not be read.")

    if not isinstance(report, dict):
        raise ValueError("Invalid quality report format.")

    if report.get("repository_id") != repository_id:
        raise ValueError(
            "Quality report repository does not match."
        )

    task_reports = report.get("task_reports", [])

    if not isinstance(task_reports, list):
        raise ValueError("Invalid quality task reports.")

    matching_reports = [
        item for item in task_reports
        if isinstance(item, dict)
        and item.get("task_id") == task_id
    ]

    if len(matching_reports) != 1:
        raise ValueError(
            "Quality report missing or contains duplicate task entries."
        )

    task_report = matching_reports[0]

    if task_report.get("status") != "passed":
        raise ValueError(
            "This task has not passed quality evaluation."
        )

    return task


def run_solution_generation(repository_id: str, task_id: str):

    get_quality_approved_task(
        repository_id,
        task_id
    )

    result = generate_reference_solution(
        task_id,
        repository_id
    )

    return {
        "message": "Reference solution generated successfully.",
        "repository_id": repository_id,
        "task_id": task_id,
        "solution": result
    }


@router.post("/generate")
def generate_solution(data: SolutionRequest):

    try:

        get_quality_approved_task(
            data.repository_id,
            data.task_id
        )

        job = submit_job(
            job_type="solution_generation",
            handler=run_solution_generation,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Reference solution generation job submitted.",
            "repository_id": data.repository_id,
            "task_id": data.task_id,
            "job": job
        }

    except (
        TaskQualityError,
        SolutionGenerationError,
        ValueError
    ) as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except JobManagerError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to submit solution generation job."
        ) from exc


@router.get("/{repository_id}/{task_id}")
def get_solution(repository_id: str, task_id: str):

    try:

        validate_identifiers(
            repository_id,
            task_id
        )

        metadata_file = get_safe_path(
            repository_id,
            task_id,
            "solution",
            "metadata.json"
        )

        patch_file = get_safe_path(
            repository_id,
            task_id,
            "solution",
            "solution.patch"
        )

        if not metadata_file.is_file() or not patch_file.is_file():
            raise HTTPException(
                status_code=404,
                detail="Reference solution not found."
            )

        if metadata_file.stat().st_size > MAX_METADATA_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Solution metadata is too large."
            )

        if patch_file.stat().st_size > MAX_PATCH_SIZE:
            raise HTTPException(
                status_code=413,
                detail="Solution patch is too large."
            )

        metadata = json.loads(
            metadata_file.read_text(encoding="utf-8")
        )

        if not isinstance(metadata, dict):
            raise ValueError("Invalid solution metadata.")

        patch = patch_file.read_text(encoding="utf-8")

        if not patch.strip():
            raise ValueError("Solution patch is empty.")

        return {
            "repository_id": repository_id,
            "task_id": task_id,
            "metadata": metadata,
            "patch": patch
        }

    except HTTPException:
        raise

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except (OSError, json.JSONDecodeError, UnicodeDecodeError):

        raise HTTPException(
            status_code=500,
            detail="Could not read reference solution."
        )