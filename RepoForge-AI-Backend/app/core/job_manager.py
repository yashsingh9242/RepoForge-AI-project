
import json
import uuid
import os
import threading

from pathlib import Path
from datetime import datetime, timezone


BASE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = BASE_DIR / "workspace"
JOBS_DIR = WORKSPACE_DIR / "jobs"

_file_lock = threading.RLock()

ALLOWED_STATUSES = {
    "pending",
    "running",
    "completed",
    "failed"
}

TERMINAL_STATUSES = {
    "completed",
    "failed"
}

ALLOWED_TRANSITIONS = {
    "pending": {"running", "failed"},
    "running": {"completed", "failed"},
    "completed": set(),
    "failed": set()
}


class JobManagerError(Exception):
    pass


def get_current_time():

    return datetime.now(timezone.utc).isoformat()


def ensure_jobs_directory():

    if WORKSPACE_DIR.is_symlink():

        raise JobManagerError(
            "Workspace directory cannot be a symbolic link."
        )

    if JOBS_DIR.is_symlink():

        raise JobManagerError(
            "Jobs directory cannot be a symbolic link."
        )

    try:

        JOBS_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        JOBS_DIR.resolve().relative_to(
            WORKSPACE_DIR.resolve()
        )

    except (OSError, ValueError) as exc:

        raise JobManagerError(
            f"Unable to initialize jobs directory: {exc}"
        ) from exc


def validate_job_id(job_id: str):

    if (
        not isinstance(job_id, str)
        or not job_id
        or len(job_id) > 100
        or not all(
            char.isalnum() or char == "-"
            for char in job_id
        )
    ):

        raise JobManagerError(
            "Invalid job ID."
        )


def get_job_file(job_id: str):

    validate_job_id(job_id)

    ensure_jobs_directory()

    job_file = JOBS_DIR / f"{job_id}.json"

    if job_file.is_symlink():

        raise JobManagerError(
            "Job file cannot be a symbolic link."
        )

    return job_file


def save_job(job: dict):

    if not isinstance(job, dict):

        raise JobManagerError(
            "Invalid job data."
        )

    job_id = job.get("job_id")

    if not job_id:

        raise JobManagerError(
            "Job ID is missing."
        )

    job_file = get_job_file(job_id)

    temporary_file = JOBS_DIR / (
        f".{job_id}.{uuid.uuid4().hex}.tmp"
    )

    try:

        with temporary_file.open(
            "x",
            encoding="utf-8"
        ) as file:

            json.dump(
                job,
                file,
                indent=4,
                ensure_ascii=False
            )

            file.flush()
            os.fsync(file.fileno())

        temporary_file.replace(job_file)

    except (OSError, TypeError, ValueError) as exc:

        try:

            if temporary_file.exists():
                temporary_file.unlink()

        except OSError:

            pass

        raise JobManagerError(
            f"Unable to save job: {exc}"
        ) from exc


def create_job(
    job_type: str,
    input_data: dict | None = None
):

    if (
        not isinstance(job_type, str)
        or not job_type.strip()
    ):

        raise JobManagerError(
            "Invalid job type."
        )

    if input_data is None:
        input_data = {}

    if not isinstance(input_data, dict):

        raise JobManagerError(
            "Job input must be a dictionary."
        )

    job_id = str(uuid.uuid4())

    current_time = get_current_time()

    job = {
        "job_id": job_id,
        "job_type": job_type,
        "status": "pending",
        "input": input_data,
        "result": None,
        "error": None,
        "created_at": current_time,
        "updated_at": current_time,
        "started_at": None,
        "completed_at": None
    }

    with _file_lock:

        save_job(job)

    return job


def get_job(job_id: str):

    job_file = get_job_file(job_id)

    with _file_lock:

        if not job_file.is_file():

            raise JobManagerError(
                "Job not found."
            )

        try:

            with job_file.open(
                "r",
                encoding="utf-8"
            ) as file:

                job = json.load(file)

            if not isinstance(job, dict):

                raise JobManagerError(
                    "Invalid job data."
                )

            if job.get("job_id") != job_id:

                raise JobManagerError(
                    "Job identity mismatch."
                )

            if job.get("status") not in ALLOWED_STATUSES:

                raise JobManagerError(
                    "Invalid stored job status."
                )

            return job

        except json.JSONDecodeError as exc:

            raise JobManagerError(
                "Job data is corrupted."
            ) from exc

        except OSError as exc:

            raise JobManagerError(
                f"Unable to read job: {exc}"
            ) from exc


def update_job(
    job_id: str,
    status: str,
    result=None,
    error=None
):

    if status not in ALLOWED_STATUSES:

        raise JobManagerError(
            "Invalid job status."
        )

    with _file_lock:

        job = get_job(job_id)

        current_status = job["status"]

        if status not in ALLOWED_TRANSITIONS[current_status]:

            raise JobManagerError(
                f"Invalid job status transition: "
                f"{current_status} -> {status}"
            )

        current_time = get_current_time()

        job["status"] = status
        job["updated_at"] = current_time

        if status == "running":

            job["started_at"] = current_time
            job["error"] = None

        elif status == "completed":

            job["result"] = result
            job["error"] = None
            job["completed_at"] = current_time

        elif status == "failed":

            job["error"] = (
                str(error)[:5000]
                if error
                else "Unknown error."
            )

            job["result"] = None
            job["completed_at"] = current_time

        save_job(job)

        return job


def list_jobs(limit: int = 50):

    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
        or limit > 500
    ):

        raise JobManagerError(
            "Job limit must be between 1 and 500."
        )

    ensure_jobs_directory()

    jobs = []

    with _file_lock:

        for job_file in JOBS_DIR.glob("*.json"):

            if job_file.is_symlink() or not job_file.is_file():
                continue

            try:

                with job_file.open(
                    "r",
                    encoding="utf-8"
                ) as file:

                    job = json.load(file)

                if (
                    isinstance(job, dict)
                    and job.get("status") in ALLOWED_STATUSES
                    and job.get("job_id") == job_file.stem
                ):

                    jobs.append(job)

            except (OSError, json.JSONDecodeError):
                continue

    jobs.sort(
        key=lambda item: item.get("created_at", ""),
        reverse=True
    )

    return jobs[:limit]


def delete_job(job_id: str):

    job_file = get_job_file(job_id)

    with _file_lock:

        job = get_job(job_id)

        if job["status"] not in TERMINAL_STATUSES:

            raise JobManagerError(
                "Only completed or failed jobs can be deleted."
            )

        try:

            job_file.unlink()

        except OSError as exc:

            raise JobManagerError(
                f"Unable to delete job: {exc}"
            ) from exc

        return {
            "message": "Job deleted successfully.",
            "job_id": job_id
        }