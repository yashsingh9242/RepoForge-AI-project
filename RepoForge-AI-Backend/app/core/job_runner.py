
import logging
import threading

from app.core.job_manager import (
    create_job,
    update_job,
    JobManagerError
)


logger = logging.getLogger(__name__)


ALLOWED_JOB_TYPES = {
    "baseline_validation",
    "repository_analysis",
    "task_generation",
    "solution_generation",
    "test_generation",
    "harbor_packaging",
    "task_validation",
    "harbor_validation",
    "report_generation"
}


MAX_ACTIVE_JOBS = 5

_active_jobs = {}

_active_jobs_lock = threading.Lock()


def execute_job(job_id: str, handler, input_data: dict):

    try:

        update_job(
            job_id=job_id,
            status="running"
        )

        result = handler(**input_data)

        update_job(
            job_id=job_id,
            status="completed",
            result=result
        )

        logger.info(
            "Background job completed successfully: %s",
            job_id
        )

    except Exception as exc:

        logger.exception(
            "Background job execution failed: %s",
            job_id
        )

        try:

            update_job(
                job_id=job_id,
                status="failed",
                error=str(exc)
            )

        except JobManagerError:

            logger.exception(
                "Unable to save failed job status: %s",
                job_id
            )

    finally:

        with _active_jobs_lock:

            _active_jobs.pop(
                job_id,
                None
            )


def submit_job(
    job_type: str,
    handler,
    input_data: dict | None = None
):

    if job_type not in ALLOWED_JOB_TYPES:

        raise ValueError(
            "Unsupported background job type."
        )

    if not callable(handler):

        raise ValueError(
            "Invalid job handler."
        )

    if input_data is None:
        input_data = {}

    if not isinstance(input_data, dict):

        raise ValueError(
            "Job input must be a dictionary."
        )

    with _active_jobs_lock:

        if len(_active_jobs) >= MAX_ACTIVE_JOBS:

            raise JobManagerError(
                "Maximum active background job limit reached."
            )

    job = create_job(
        job_type=job_type,
        input_data=input_data
    )

    if not isinstance(job, dict):

        raise JobManagerError(
            "Invalid response from job manager."
        )

    job_id = job.get("job_id")

    if not job_id:

        raise JobManagerError(
            "Job manager did not return a valid job ID."
        )

    worker = threading.Thread(
        target=execute_job,
        args=(job_id, handler, input_data),
        name=f"repoforge-job-{job_id}",
        daemon=True
    )

    with _active_jobs_lock:

        if job_id in _active_jobs:

            raise JobManagerError(
                "Duplicate active job ID."
            )

        if len(_active_jobs) >= MAX_ACTIVE_JOBS:

            raise JobManagerError(
                "Maximum active background job limit reached."
            )

        _active_jobs[job_id] = worker

    try:

        worker.start()

    except Exception as exc:

        with _active_jobs_lock:

            _active_jobs.pop(
                job_id,
                None
            )

        try:

            update_job(
                job_id=job_id,
                status="failed",
                error=f"Unable to start background job: {exc}"
            )

        except JobManagerError:

            logger.exception(
                "Unable to save job startup failure: %s",
                job_id
            )

        raise JobManagerError(
            f"Unable to start background job: {exc}"
        ) from exc

    return {
        "message": "Background job submitted successfully.",
        "job_id": job_id,
        "status": "pending"
    }


def get_active_job_count():

    with _active_jobs_lock:

        return len(_active_jobs)