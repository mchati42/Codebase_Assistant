import logging
from functools import lru_cache

from app.core.config import get_settings
from app.services.repository_service import RepositoryService
from app.services.service_factory import build_repository_service
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_service() -> RepositoryService:
    service, _engine, _session_factory = build_repository_service(get_settings())
    return service


@celery_app.task(name="app.workers.tasks.index_repository")
def index_repository_task(repository_id: int) -> dict:
    service = _get_service()
    try:
        record = service.index_repository(repository_id)
        return {
            "repository_id": repository_id,
            "status": record.status,
            "files_count": record.files_count,
            "chunks_count": record.chunks_count,
        }
    except Exception as exc:
        logger.exception("Indexing repository %s failed", repository_id)
        return {
            "repository_id": repository_id,
            "status": "failed",
            "error": str(exc),
        }
