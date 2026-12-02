
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.repository.baseline import (
    pin_repository_baseline,
    get_repository_baseline,
    run_baseline_validation,
    BaselineError
)

from app.repository.clone import APPROVED_REPOSITORIES

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/baselines",
    tags=["Repository Baselines"]
)


REPOSITORY_ID_PATTERN = re.compile(
    r"^[a-zA-Z0-9_-]{1,50}$"
)


class BaselineRequest(BaseModel):

    repository_id: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )


def execute_baseline_validation(repository_id: str):

    return run_baseline_validation(
        repository_id
    )


@router.post("/pin")
def pin_baseline(data: BaselineRequest):

    if data.repository_id not in APPROVED_REPOSITORIES:

        raise HTTPException(
            status_code=404,
            detail="Repository is not approved."
        )

    try:

        baseline = pin_repository_baseline(
            data.repository_id
        )

        return {
            "message": "Repository baseline pinned successfully.",
            "baseline": baseline,
            "next_step": (
                "Submit baseline validation before generating tasks."
            )
        }

    except BaselineError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to pin repository baseline."
        ) from exc


@router.post("/validate")
def validate_baseline(data: BaselineRequest):

    if data.repository_id not in APPROVED_REPOSITORIES:

        raise HTTPException(
            status_code=404,
            detail="Repository is not approved."
        )

    try:

        baseline = get_repository_baseline(
            data.repository_id
        )

        if baseline.get("baseline_validation_status") == "passed":

            raise HTTPException(
                status_code=409,
                detail="Baseline has already passed validation."
            )

        job = submit_job(
            job_type="baseline_validation",
            handler=execute_baseline_validation,
            input_data={
                "repository_id": data.repository_id
            }
        )

        return {
            "message": "Baseline validation job submitted.",
            "repository_id": data.repository_id,
            "job": job
        }

    except HTTPException:
        raise

    except (
        BaselineError,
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
            detail="Unable to submit baseline validation job."
        ) from exc


@router.get("/{repository_id}")
def get_baseline(repository_id: str):

    if not REPOSITORY_ID_PATTERN.fullmatch(
        repository_id or ""
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid repository ID."
        )

    if repository_id not in APPROVED_REPOSITORIES:

        raise HTTPException(
            status_code=404,
            detail="Repository is not approved."
        )

    try:

        baseline = get_repository_baseline(
            repository_id
        )

        return {
            "baseline": baseline
        }

    except BaselineError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve repository baseline."
        ) from exc