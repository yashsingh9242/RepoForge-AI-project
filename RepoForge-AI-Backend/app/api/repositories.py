
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.repository.clone import (
    clone_repository,
    RepositoryCloneError,
    APPROVED_REPOSITORIES
)


router = APIRouter(
    prefix="/api/repositories",
    tags=["Repositories"]
)


class RepositorySelection(BaseModel):
    repository_id: str = Field(
        min_length=1,
        max_length=50
    )


class RepositoryCloneRequest(BaseModel):
    repository_id: str = Field(
        min_length=1,
        max_length=50
    )


@router.get("")
def get_repositories():

    return {
        "items": [
            {
                "id": repository_id,
                "name": repository["name"],
                "url": repository["url"],
                "provider": f"{repository['owner']} · {repository['language']}",
                "language": repository["language"],
                "status": "approved"
            }
            for repository_id, repository
            in APPROVED_REPOSITORIES.items()
        ]
    }


@router.post("/select")
def select_repository(data: RepositorySelection):

    repository = APPROVED_REPOSITORIES.get(
        data.repository_id
    )

    if repository is None:
        raise HTTPException(
            status_code=404,
            detail="Repository not found or not approved."
        )

    return {
        "message": "Repository selected successfully.",
        "repository_id": data.repository_id,
        "repository": repository
    }


@router.post("/clone")
def clone_selected_repository(data: RepositoryCloneRequest):

    if data.repository_id not in APPROVED_REPOSITORIES:
        raise HTTPException(
            status_code=404,
            detail="Repository is not approved."
        )

    try:

        return clone_repository(
            data.repository_id
        )

    except RepositoryCloneError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc