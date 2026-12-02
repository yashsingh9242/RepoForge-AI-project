
import json
import tempfile

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.repository.clone import APPROVED_REPOSITORIES
from app.analyzers.repository_analyzer import analyze_repository

from app.core.job_runner import submit_job
from app.core.job_manager import JobManagerError


router = APIRouter(
    prefix="/api/repositories",
    tags=["Repository Analysis"]
)

BASE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = BASE_DIR / "workspace"


class AnalysisRequest(BaseModel):

    repository_id: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_-]+$"
    )


def get_repository_path(repository_id: str):

    if repository_id not in APPROVED_REPOSITORIES:
        raise ValueError("Repository is not approved.")

    if WORKSPACE_DIR.is_symlink():
        raise ValueError("Invalid workspace directory.")

    repository_path = WORKSPACE_DIR / repository_id

    if repository_path.is_symlink():
        raise ValueError("Repository path cannot be a symbolic link.")

    if not repository_path.is_dir():
        raise ValueError("Repository not cloned. Clone it first.")

    try:
        repository_path.resolve().relative_to(
            WORKSPACE_DIR.resolve()
        )
    except (ValueError, OSError):
        raise ValueError("Invalid repository path.")

    return repository_path


def save_analysis(repository_id: str, result: dict):

    analysis_file = (
        WORKSPACE_DIR / f"{repository_id}_analysis.json"
    )

    if analysis_file.is_symlink():
        raise RuntimeError("Analysis file cannot be a symbolic link.")

    temporary_file = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=WORKSPACE_DIR,
            prefix=f"{repository_id}_analysis_",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_file = Path(file.name)

            json.dump(
                result,
                file,
                indent=4,
                ensure_ascii=False
            )

            file.flush()

        temporary_file.replace(analysis_file)

    except (OSError, TypeError, ValueError) as exc:

        if temporary_file is not None:
            temporary_file.unlink(missing_ok=True)

        raise RuntimeError(
            f"Could not save repository analysis: {exc}"
        ) from exc

    return analysis_file


def run_repository_analysis(repository_id: str):

    repository_path = get_repository_path(repository_id)

    result = analyze_repository(repository_path)

    if not isinstance(result, dict):
        raise RuntimeError(
            "Repository analyzer returned an invalid result."
        )

    analysis_file = save_analysis(
        repository_id,
        result
    )

    return {
        "message": "Repository analysis completed.",
        "repository_id": repository_id,
        "analysis_file": str(
            analysis_file.relative_to(BASE_DIR)
        ),
        "analysis": result
    }


@router.post("/analyze")
def analyze_selected_repository(data: AnalysisRequest):

    repository_id = data.repository_id

    try:

        get_repository_path(repository_id)

        job = submit_job(
            job_type="repository_analysis",
            handler=run_repository_analysis,
            input_data={
                "repository_id": repository_id
            }
        )

        return {
            "message": "Repository analysis job submitted.",
            "repository_id": repository_id,
            "job": job
        }

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except JobManagerError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to submit repository analysis job."
        ) from exc