
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.validators.harbor_validator import (
    validate_harbor_package
)

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/harbor-validation",
    tags=["Harbor Validation"]
)


class HarborValidationRequest(BaseModel):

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


def run_harbor_validation(
    repository_id: str,
    task_id: str
):

    result = validate_harbor_package(
        repository_id=repository_id,
        task_id=task_id
    )

    return {
        "message": "Harbor package validation completed.",
        "repository_id": repository_id,
        "task_id": task_id,
        "result": result
    }


@router.post("/run")
def run_harbor_validation_job(
    data: HarborValidationRequest
):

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
            job_type="harbor_validation",
            handler=run_harbor_validation,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Harbor validation job submitted successfully.",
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
            detail="Unable to submit Harbor validation job."
        ) from exc
