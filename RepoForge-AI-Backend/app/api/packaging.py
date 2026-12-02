
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.packaging.harbor_packager import (
    package_task,
    HarborPackagingError
)

from app.repository.clone import APPROVED_REPOSITORIES

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/packaging",
    tags=["Harbor Packaging"]
)


class PackagingRequest(BaseModel):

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


def run_harbor_packaging(
    repository_id: str,
    task_id: str
):

    if repository_id not in APPROVED_REPOSITORIES:
        raise ValueError("Repository is not approved.")

    if not re.fullmatch(r"task-\d{2}", task_id):
        raise ValueError("Invalid task ID.")

    result = package_task(
        repository_id=repository_id,
        task_id=task_id
    )

    return {
        "message": "Harbor package created successfully.",
        "repository_id": repository_id,
        "task_id": task_id,
        "result": result
    }


@router.post("/create")
def create_harbor_package(data: PackagingRequest):

    if data.repository_id not in APPROVED_REPOSITORIES:
        raise HTTPException(
            status_code=400,
            detail="Repository is not approved."
        )

    try:

        job = submit_job(
            job_type="harbor_packaging",
            handler=run_harbor_packaging,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Harbor packaging job submitted successfully.",
            "repository_id": data.repository_id,
            "task_id": data.task_id,
            "job": job
        }

    except (ValueError, JobManagerError) as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unable to submit Harbor packaging job."
        )