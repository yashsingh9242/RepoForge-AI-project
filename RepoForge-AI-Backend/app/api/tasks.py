
import json
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.generators.task_generator import (
    generate_tasks,
    GENERATED_TASKS_DIR,
    TaskGenerationError
)

from app.generators.task_quality import (
    evaluate_task_quality,
    TaskQualityError
)

from app.repository.baseline import (
    require_validated_baseline,
    BaselineError
)

from app.repository.clone import APPROVED_REPOSITORIES

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/repoforge/tasks",
    tags=["Tasks"]
)


TASK_ID_PATTERN = re.compile(r"^task-\d{2}$")


class TaskGenerationRequest(BaseModel):

    repository_id: str = Field(
        min_length=1,
        max_length=100
    )


def run_task_generation(repository_id: str):

    # Verify that the repository baseline has passed validation.

    try:

        baseline = require_validated_baseline(
            repository_id
        )

    except BaselineError as exc:

        raise TaskGenerationError(
            f"Task generation blocked: {exc}"
        ) from exc

    # Generate exactly five feature tasks.

    generation_result = generate_tasks(
        repository_id
    )

    # Verify that generated tasks use the pinned commit.

    if (
        generation_result.get("commit_sha")
        != baseline.get("commit_sha")
    ):

        raise TaskGenerationError(
            "Generated task commit does not match the pinned baseline."
        )

    # Evaluate generated task quality.

    quality_result = evaluate_task_quality(
        repository_id
    )

    return {
        "message": "Task generation and quality evaluation completed.",
        "repository_id": repository_id,
        "commit_sha": baseline["commit_sha"],
        "generation": generation_result,
        "quality": quality_result,
        "next_step": (
            "Generate solutions for tasks that pass quality review."
            if quality_result.get("overall_status") == "passed"
            else "Review task quality issues before continuing."
        )
    }


@router.post("/generate")
def create_tasks(data: TaskGenerationRequest):

    if data.repository_id not in APPROVED_REPOSITORIES:

        raise HTTPException(
            status_code=404,
            detail="Repository is not approved."
        )

    try:

        require_validated_baseline(
            data.repository_id
        )

        job = submit_job(
            job_type="task_generation",
            handler=run_task_generation,
            input_data={
                "repository_id": data.repository_id
            }
        )

        return {
            "message": "Task generation job submitted successfully.",
            "repository_id": data.repository_id,
            "job": job
        }

    except (
        BaselineError,
        TaskGenerationError,
        TaskQualityError,
        ValueError,
        JobManagerError
    ) as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to submit task generation job."
        ) from exc


@router.get("/")
def get_all_tasks():

    if GENERATED_TASKS_DIR.is_symlink():

        raise HTTPException(
            status_code=400,
            detail="Generated tasks directory cannot be a symbolic link."
        )

    if not GENERATED_TASKS_DIR.exists():

        return {
            "repositories": []
        }

    all_tasks = []

    for task_file in GENERATED_TASKS_DIR.glob("*_tasks.json"):

        if task_file.is_symlink():
            continue

        try:

            data = json.loads(
                task_file.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(data, dict):

                all_tasks.append(data)

            elif isinstance(data, list):

                all_tasks.append({
                    "repository_id": task_file.stem.replace(
                        "_tasks",
                        ""
                    ),
                    "tasks": data
                })

        except (json.JSONDecodeError, OSError):
            continue

    return {
        "repositories": all_tasks
    }


@router.get("/{task_id}")
def get_task(task_id: str):

    if not TASK_ID_PATTERN.fullmatch(task_id or ""):

        raise HTTPException(
            status_code=400,
            detail="Invalid task ID."
        )

    if GENERATED_TASKS_DIR.is_symlink():

        raise HTTPException(
            status_code=400,
            detail="Generated tasks directory cannot be a symbolic link."
        )

    if not GENERATED_TASKS_DIR.exists():

        raise HTTPException(
            status_code=404,
            detail="No generated tasks found."
        )

    matches = []

    for task_file in GENERATED_TASKS_DIR.glob("*_tasks.json"):

        if task_file.is_symlink():
            continue

        try:

            data = json.loads(
                task_file.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(data, dict):

                tasks = data.get("tasks", [])

            elif isinstance(data, list):

                tasks = data

            else:
                continue

            if not isinstance(tasks, list):
                continue

            for task in tasks:

                if (
                    isinstance(task, dict)
                    and task.get("task_id") == task_id
                ):

                    matches.append(task)

        except (json.JSONDecodeError, OSError):
            continue

    if not matches:

        raise HTTPException(
            status_code=404,
            detail="Task not found."
        )

    if len(matches) > 1:

        raise HTTPException(
            status_code=409,
            detail="Task ID exists in multiple repositories."
        )

    return {
        "task": matches[0]
    }