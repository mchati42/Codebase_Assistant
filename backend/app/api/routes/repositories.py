from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.dependencies import (
    get_app_settings,
    get_current_user,
    get_repository_service,
)
from app.core.config import Settings
from app.schemas.repository import (
    RepositoryCreate,
    RepositoryResponse,
    SourceChunkResponse,
    SourceViewResponse,
)
from app.services.auth_service import UserRecord
from app.services.repository_service import (
    InvalidRepositoryError,
    RepositoryNotFoundError,
    RepositoryRecord,
    RepositoryService,
    SourceNotFoundError,
)

router = APIRouter()


def repository_name(repository: RepositoryRecord) -> str:
    if repository.source_type == "github":
        parsed = urlparse(repository.source)
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2:
            name = parts[1]
            if name.endswith(".git"):
                name = name[:-4]
            return f"{parts[0]}/{name}"
    return Path(repository.source).name or repository.source


def _to_response(repository: RepositoryRecord) -> RepositoryResponse:
    return RepositoryResponse(
        id=repository.id,
        name=repository_name(repository),
        source=repository.source,
        source_type=repository.source_type,
        status=repository.status,
        files_count=repository.files_count,
        chunks_count=repository.chunks_count,
        error=repository.error,
        created_at=repository.created_at,
    )


@router.post(
    "/repositories",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_repository(
    repository: RepositoryCreate,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
    settings: Settings = Depends(get_app_settings),
) -> RepositoryResponse:
    if repository.local_path is not None and not settings.allow_local_repositories:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local filesystem repositories are disabled in this deployment. Use a public GitHub URL.",
        )
    try:
        record = service.create_repository(
            local_path=repository.local_path,
            github_url=str(repository.github_url) if repository.github_url else None,
            defer=settings.use_celery,
            user_id=user.id,
        )
    except InvalidRepositoryError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if settings.use_celery:
        try:
            from app.workers.tasks import index_repository_task

            index_repository_task.delay(record.id)
        except Exception as exc:
            try:
                service.delete_repository(record.id, user_id=user.id)
            except Exception:
                pass
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Could not enqueue indexing task: {exc}",
            ) from exc

    return _to_response(record)


@router.get("/repositories", response_model=list[RepositoryResponse])
def get_repositories(
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> list[RepositoryResponse]:
    return [
        _to_response(repository)
        for repository in service.list_repositories(user_id=user.id)
    ]


@router.get("/repositories/{repository_id}", response_model=RepositoryResponse)
def get_repository(
    repository_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryResponse:
    try:
        repository = service.get_repository(repository_id, user_id=user.id)
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return _to_response(repository)


@router.get(
    "/repositories/{repository_id}/source",
    response_model=SourceViewResponse,
)
def get_repository_source(
    repository_id: int,
    path: str = Query(min_length=1, max_length=2048),
    start_line: int = Query(ge=1),
    end_line: int = Query(ge=1),
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> SourceViewResponse:
    try:
        record = service.get_repository(repository_id, user_id=user.id)
        _source, language, chunks = service.get_source_chunks(
            repository_id=repository_id,
            path=path,
            start_line=start_line,
            end_line=end_line,
            user_id=user.id,
        )
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SourceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return SourceViewResponse(
        repository_id=repository_id,
        repository_name=repository_name(record),
        path=path.strip().lstrip("/"),
        language=language,
        start_line=start_line,
        end_line=end_line,
        chunks=[SourceChunkResponse(**chunk) for chunk in chunks],
    )


@router.delete(
    "/repositories/{repository_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_repository(
    repository_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> Response:
    try:
        service.delete_repository(repository_id, user_id=user.id)
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return Response(status_code=status.HTTP_204_NO_CONTENT)
