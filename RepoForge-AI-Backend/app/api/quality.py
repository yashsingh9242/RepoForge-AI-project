
import json
import re

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.generators.task_quality import (
    evaluate_task_quality,
    TaskQualityError
)


BASE_DIR = Path(__file__).resolve().parents[2]
GENERATED_TASKS_DIR = BASE_DIR / "generated_tasks"

MAX_REPORT_SIZE = 2 * 1024 * 1024


router = APIRouter(
    prefix="/api/quality",
    tags=["Task Quality"]
)


class QualityRequest(BaseModel):

    repository_id: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_-]+$"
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


@router.post("/evaluate")
def evaluate_quality(data: QualityRequest):

    try:

        return evaluate_task_quality(
            data.repository_id
        )

    except TaskQualityError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unexpected error during task quality evaluation."
        ) from exc


@router.get("/{repository_id}")
def get_quality_report(repository_id: str):

    validate_repository_id(repository_id)

    if GENERATED_TASKS_DIR.is_symlink():

        raise HTTPException(
            status_code=400,
            detail="Invalid generated tasks directory."
        )

    report_file = (
        GENERATED_TASKS_DIR
        / repository_id
        / "quality_report.json"
    )

    if report_file.is_symlink():

        raise HTTPException(
            status_code=400,
            detail="Quality report cannot be a symbolic link."
        )

    try:

        root = GENERATED_TASKS_DIR.resolve()

        resolved_file = report_file.resolve(strict=True)

        resolved_file.relative_to(root)

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Quality report not found."
        )

    except (ValueError, OSError):

        raise HTTPException(
            status_code=400,
            detail="Invalid quality report path."
        )

    if not resolved_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Quality report not found."
        )

    try:

        if resolved_file.stat().st_size > MAX_REPORT_SIZE:

            raise HTTPException(
                status_code=413,
                detail="Quality report exceeds the permitted size."
            )

        report = json.loads(
            resolved_file.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(report, dict):

            raise HTTPException(
                status_code=500,
                detail="Quality report must contain a JSON object."
            )

        return report

    except HTTPException:
        raise

    except (json.JSONDecodeError, UnicodeDecodeError):

        raise HTTPException(
            status_code=500,
            detail="Quality report file is invalid."
        )

    except OSError:

        raise HTTPException(
            status_code=500,
            detail="Unable to read quality report."
        )
