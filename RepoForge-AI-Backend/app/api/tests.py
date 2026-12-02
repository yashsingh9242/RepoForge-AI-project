
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.generators.test_generator import (
    generate_test_cases,
    TestGenerationError
)

from app.repository.clone import APPROVED_REPOSITORIES

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/tests",
    tags=["Test Generation"]
)


class TestGenerationRequest(BaseModel):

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


def run_test_generation(repository_id: str, task_id: str):

    if repository_id not in APPROVED_REPOSITORIES:
        raise ValueError("Repository is not approved.")

    result = generate_test_cases(
        task_id=task_id,
        repository_id=repository_id
    )

    return {
        "message": "Test generation completed successfully.",
        "repository_id": repository_id,
        "task_id": task_id,
        "result": result
    }


@router.post("/generate")
def generate_tests(data: TestGenerationRequest):

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]{1,100}",
        data.repository_id
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository ID."
        )

    if data.repository_id not in APPROVED_REPOSITORIES:
        raise HTTPException(
            status_code=400,
            detail="Repository is not approved."
        )

    try:

        job = submit_job(
            job_type="test_generation",
            handler=run_test_generation,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Test generation job submitted successfully.",
            "repository_id": data.repository_id,
            "task_id": data.task_id,
            "job": job
        }

    except (
        TestGenerationError,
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
            detail="Unable to submit test generation job."
        ) from exc