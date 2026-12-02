
import json
import os
import re

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.reports.report_generator import (
    build_project_report
)

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


BASE_DIR = Path(__file__).resolve().parents[2]
GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

MAX_REPORT_SIZE = 2 * 1024 * 1024

router = APIRouter(
    prefix="/api/repoforge/reports",
    tags=["Reports"]
)


class ReportRequest(BaseModel):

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


def validate_repository_id(repository_id: str):

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]{1,100}",
        repository_id
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid repository ID."
        )


def validate_task_id(task_id: str):

    if not re.fullmatch(r"task-\d{2}", task_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid task ID."
        )


def get_safe_report_file(repository_id: str, task_id: str):

    validate_repository_id(repository_id)
    validate_task_id(task_id)

    if GENERATED_TASKS_DIR.is_symlink():
        raise HTTPException(
            status_code=400,
            detail="Invalid generated tasks directory."
        )

    report_file = (
        GENERATED_TASKS_DIR
        / repository_id
        / task_id
        / "report.json"
    )

    if report_file.is_symlink():
        raise HTTPException(
            status_code=400,
            detail="Report file cannot be a symbolic link."
        )

    try:

        root = GENERATED_TASKS_DIR.resolve()

        resolved_file = report_file.resolve(strict=True)

        resolved_file.relative_to(root)

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    except (ValueError, OSError):

        raise HTTPException(
            status_code=400,
            detail="Invalid report path."
        )

    if not resolved_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Report not found."
        )

    return resolved_file


def read_report(report_file: Path):

    try:

        if report_file.stat().st_size > MAX_REPORT_SIZE:

            raise HTTPException(
                status_code=413,
                detail="Report exceeds the permitted size."
            )

        report = json.loads(
            report_file.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(report, dict):

            raise HTTPException(
                status_code=500,
                detail="Report must contain a JSON object."
            )

        return report

    except HTTPException:
        raise

    except (json.JSONDecodeError, UnicodeDecodeError):

        raise HTTPException(
            status_code=500,
            detail="Report file contains invalid JSON."
        )

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="Unable to read report."
        )


def run_report_generation(repository_id: str, task_id: str):

    result = build_project_report(
        repository_id=repository_id,
        task_id=task_id
    )

    return {
        "message": "Project report generated successfully.",
        "repository_id": repository_id,
        "task_id": task_id,
        "report": result
    }


@router.post("/generate")
def generate_report(data: ReportRequest):

    try:

        job = submit_job(
            job_type="report_generation",
            handler=run_report_generation,
            input_data={
                "repository_id": data.repository_id,
                "task_id": data.task_id
            }
        )

        return {
            "message": "Report generation job submitted successfully.",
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
            detail="Unable to submit report generation job."
        ) from exc


@router.get("/")
def get_all_reports():

    reports = []

    if GENERATED_TASKS_DIR.is_symlink():

        raise HTTPException(
            status_code=400,
            detail="Invalid generated tasks directory."
        )

    if not GENERATED_TASKS_DIR.exists():

        return {
            "total_reports": 0,
            "reports": []
        }

    root = GENERATED_TASKS_DIR.resolve()

    for current_root, directories, files in os.walk(
        root,
        followlinks=False
    ):

        current_path = Path(current_root)

        directories[:] = [
            name for name in directories
            if not (current_path / name).is_symlink()
        ]

        if "report.json" not in files:
            continue

        report_file = current_path / "report.json"

        if report_file.is_symlink():
            continue

        try:

            resolved_file = report_file.resolve(strict=True)

            resolved_file.relative_to(root)

            if not resolved_file.is_file():
                continue

            if resolved_file.stat().st_size > MAX_REPORT_SIZE:
                continue

            report = json.loads(
                resolved_file.read_text(
                    encoding="utf-8"
                )
            )

            if not isinstance(report, dict):
                continue

            reports.append({
                "report_id": report.get("report_id"),
                "repository_id": report.get("repository_id"),
                "task_id": report.get("task_id"),
                "overall_status": report.get("overall_status"),
                "generated_at": report.get("generated_at")
            })

        except (
            ValueError,
            OSError,
            json.JSONDecodeError,
            UnicodeDecodeError
        ):
            continue

    return {
        "total_reports": len(reports),
        "reports": reports
    }


@router.get("/{repository_id}/{task_id}")
def get_report(repository_id: str, task_id: str):

    report_file = get_safe_report_file(
        repository_id,
        task_id
    )

    report = read_report(report_file)

    if report.get("repository_id") != repository_id:
        raise HTTPException(
            status_code=409,
            detail="Report repository ID does not match."
        )

    if report.get("task_id") != task_id:
        raise HTTPException(
            status_code=409,
            detail="Report task ID does not match."
        )

    return report