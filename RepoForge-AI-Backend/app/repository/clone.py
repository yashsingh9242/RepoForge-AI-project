
import os
import re
import shutil
import tempfile

from pathlib import Path

from git import Repo, GitCommandError, InvalidGitRepositoryError


BASE_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = BASE_DIR / "workspace"

SHA_PATTERN = re.compile(r"^[a-fA-F0-9]{40}$")


APPROVED_REPOSITORIES = {
    "click": {
        "name": "Click",
        "owner": "pallets",
        "url": "https://github.com/pallets/click.git",
        "language": "Python"
    },
    "zod": {
        "name": "Zod",
        "owner": "colinhacks",
        "url": "https://github.com/colinhacks/zod.git",
        "language": "TypeScript"
    },
    "jsoncpp": {
        "name": "JsonCpp",
        "owner": "open-source-parsers",
        "url": "https://github.com/open-source-parsers/jsoncpp.git",
        "language": "C++"
    }
}


class RepositoryCloneError(Exception):
    pass


def normalize_url(url: str) -> str:

    if not isinstance(url, str):
        return ""

    return (
        url.strip()
        .rstrip("/")
        .removesuffix(".git")
        .lower()
    )


def validate_repository_id(repository_id: str):

    if (
        not isinstance(repository_id, str)
        or repository_id not in APPROVED_REPOSITORIES
    ):
        raise RepositoryCloneError(
            "Repository is not approved."
        )


def validate_workspace():

    WORKSPACE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if WORKSPACE_DIR.is_symlink():
        raise RepositoryCloneError(
            "Workspace cannot be a symbolic link."
        )

    return WORKSPACE_DIR.resolve()


def validate_commit_sha(commit_sha: str):

    if (
        not isinstance(commit_sha, str)
        or not SHA_PATTERN.fullmatch(commit_sha)
    ):
        raise RepositoryCloneError(
            "Invalid Git commit SHA."
        )

    return commit_sha


def verify_existing_repository(
    repository_id: str,
    repository_path: Path,
    repository_info: dict
):

    if repository_path.is_symlink():
        raise RepositoryCloneError(
            "Repository path cannot be a symbolic link."
        )

    if not repository_path.is_dir():
        raise RepositoryCloneError(
            "Repository destination is not a directory."
        )

    try:

        repo = Repo(repository_path)

        if repo.bare:
            raise RepositoryCloneError(
                "Repository is empty."
            )

        actual_path = Path(
            repo.working_tree_dir
        ).resolve()

        if actual_path != repository_path.resolve():
            raise RepositoryCloneError(
                "Repository path verification failed."
            )

        if "origin" not in repo.remotes:
            raise RepositoryCloneError(
                "Repository origin remote is missing."
            )

        actual_url = repo.remotes.origin.url
        expected_url = repository_info["url"]

        if normalize_url(actual_url) != normalize_url(expected_url):
            raise RepositoryCloneError(
                "Existing repository URL does not match the approved repository."
            )

        if repo.is_dirty(untracked_files=True):
            raise RepositoryCloneError(
                "Repository has local changes. Manual review required."
            )

        commit_sha = validate_commit_sha(
            repo.head.commit.hexsha
        )

        return {
            "message": "Repository already exists.",
            "repository_id": repository_id,
            "repository_name": repository_info["name"],
            "local_path": str(repository_path),
            "commit_sha": commit_sha,
            "status": "already_cloned"
        }

    except RepositoryCloneError:
        raise

    except (
        GitCommandError,
        InvalidGitRepositoryError,
        OSError
    ) as exc:

        raise RepositoryCloneError(
            f"Unable to verify existing repository: {exc}"
        ) from exc


def clone_repository(repository_id: str):

    validate_repository_id(repository_id)

    repository_info = APPROVED_REPOSITORIES[repository_id]

    workspace = validate_workspace()

    repository_path = workspace / repository_id

    if repository_path.exists() or repository_path.is_symlink():

        return verify_existing_repository(
            repository_id=repository_id,
            repository_path=repository_path,
            repository_info=repository_info
        )

    temporary_path = Path(
        tempfile.mkdtemp(
            prefix=f".{repository_id}_",
            dir=str(workspace)
        )
    )

    try:

        repo = Repo.clone_from(
            repository_info["url"],
            temporary_path,
            depth=1
        )

        if repo.bare:
            raise RepositoryCloneError(
                "Cloned repository is empty."
            )

        commit_sha = validate_commit_sha(
            repo.head.commit.hexsha
        )

        if "origin" not in repo.remotes:
            raise RepositoryCloneError(
                "Cloned repository has no origin remote."
            )

        if normalize_url(
            repo.remotes.origin.url
        ) != normalize_url(repository_info["url"]):

            raise RepositoryCloneError(
                "Cloned repository URL verification failed."
            )

        if repo.is_dirty(untracked_files=True):
            raise RepositoryCloneError(
                "Cloned repository contains unexpected local changes."
            )

        if repository_path.exists() or repository_path.is_symlink():
            raise RepositoryCloneError(
                "Repository destination already exists."
            )

        os.replace(
            str(temporary_path),
            str(repository_path)
        )

        return {
            "message": "Repository cloned successfully.",
            "repository_id": repository_id,
            "repository_name": repository_info["name"],
            "local_path": str(repository_path),
            "commit_sha": commit_sha,
            "status": "cloned"
        }

    except RepositoryCloneError:
        raise

    except Exception as exc:

        raise RepositoryCloneError(
            f"Repository cloning failed: {exc}"
        ) from exc

    finally:

        if temporary_path.exists() and not temporary_path.is_symlink():

            shutil.rmtree(
                temporary_path,
                ignore_errors=True
            )