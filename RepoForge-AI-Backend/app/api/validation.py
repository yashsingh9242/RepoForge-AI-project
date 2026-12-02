
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.validators.task_validator import (
    validate_task_package
)

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError, list_jobs


router = APIRouter(
    prefix="/api/validation",
    tags=["Task Validation"]
)


class ValidationRequest(BaseModel):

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


def run_task_validation(
    repository_id: str,
    task_id: str
):

    result = validate_task_package(
        repository_id=repository_id,
        task_id=task_id
    )

    return {
        "message": "Task validation completed.",
        "repository_id": repository_id,
        "task_id": task_id,
        "result": result
    }


@router.post("/run")
def run_validation(data: ValidationRequest):

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]{1,100}",
        data.repository_id
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid repository ID."
        )

    try:

        job = submit_job(
            job_type="task_validation",
            handler=run_task_validation,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Task validation job submitted successfully.",
            "repository_id": data.repository_id,
            "task_id": data.task_id,
            "job": job
        }

    except (ValueError, JobManagerError) as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to submit task validation job."
        ) from exc


compat_router = APIRouter(
    prefix="/api",
    tags=["Task Validation"]
)

VALIDATION_JOB_TYPES = {"task_validation", "harbor_validation"}


def _validation_status(job: dict) -> str:

    if job.get("status") == "failed":
        return "failed"

    if job.get("status") != "completed":
        return job.get("status") or "pending"

    result = (job.get("result") or {}).get("result") or {}
    overall = result.get("overall_status") or result.get("status")

    return "passed" if overall == "passed" else "pending"


def _validation_item(job: dict) -> dict:

    job_input = job.get("input") or {}
    result = (job.get("result") or {}).get("result") or {}
    status = _validation_status(job)
    executed = result.get("execution_status") not in (None, "not_run")

    return {
        "id": job.get("job_id"),
        "taskId": job_input.get("task_id"),
        "taskTitle": f"{job_input.get('task_id', 'task')} ({job.get('job_type')})",
        "repositoryName": job_input.get("repository_id"),
        "status": status,
        "nopResult": {"status": status if executed else "not run"},
        "oracleResult": {"status": status if executed else "not run"},
        "logs": job.get("error") or (job.get("result") or {}).get("message") or result.get("message"),
        "createdAt": job.get("created_at")
    }


@compat_router.get("/validations")
def get_validations(limit: int = 100):

    if limit < 1 or limit > 500:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 500."
        )

    try:
        jobs = [
            job for job in list_jobs(limit=limit)
            if job.get("job_type") in VALIDATION_JOB_TYPES
        ]
        return {"items": [_validation_item(job) for job in jobs]}

    except JobManagerError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve validation results."
        ) from exc
