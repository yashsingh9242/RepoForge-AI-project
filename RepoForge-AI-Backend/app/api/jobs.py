
import uuid

from fastapi import APIRouter, HTTPException, Query

from app.core.job_manager import (
    get_job,
    list_jobs,
    delete_job,
    JobManagerError
)


router = APIRouter(
    prefix="/api/jobs",
    tags=["Background Jobs"]
)


def validate_job_id(job_id: str):

    try:

        parsed_id = uuid.UUID(job_id)

        if str(parsed_id) != job_id.lower():
            raise ValueError("Invalid UUID format.")

    except (ValueError, AttributeError, TypeError):

        raise HTTPException(
            status_code=400,
            detail="Invalid job ID."
        )


@router.get("/")
def get_all_jobs(
    limit: int = Query(
        default=50,
        ge=1,
        le=500
    )
):

    try:

        jobs = list_jobs(limit=limit)

        return {
            "success": True,
            "total_jobs": len(jobs),
            "jobs": jobs
        }

    except JobManagerError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve jobs."
        )


@router.get("/{job_id}")
def get_job_status(job_id: str):

    validate_job_id(job_id)

    try:

        job = get_job(job_id)

        return {
            "success": True,
            "job": job
        }

    except JobManagerError as exc:

        message = str(exc)

        status_code = (
            404 if "not found" in message.lower()
            else 400
        )

        raise HTTPException(
            status_code=status_code,
            detail=message
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unexpected error while retrieving job."
        )


@router.delete("/{job_id}")
def remove_job(job_id: str):

    validate_job_id(job_id)

    try:

        result = delete_job(job_id)

        return {
            "success": True,
            **result
        }

    except JobManagerError as exc:

        message = str(exc)

        if "not found" in message.lower():

            status_code = 404

        elif "only completed or failed" in message.lower():

            status_code = 409

        else:

            status_code = 400

        raise HTTPException(
            status_code=status_code,
            detail=message
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Unable to delete job."
        )