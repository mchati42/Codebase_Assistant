from fastapi import APIRouter

from app.schemas.repository import RepositoryCreate

router = APIRouter()


@router.post("/repositories")
def create_repository(repository: RepositoryCreate):
    return {
        "github_url": repository.github_url
    }


@router.get("/repositories")
def get_repositories():
    return {"message": "List of repositories"}


@router.delete("/repositories/{repository_id}")
def delete_repository(repository_id: int):
    return {
        "message": f"Repository {repository_id} deleted"
    }
