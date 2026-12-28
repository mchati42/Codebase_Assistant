from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.about import router as about_router
from app.api.routes.auth import router as auth_router
from app.api.routes.chat import router as chat_router
from app.api.routes.health import router as health_router
from app.api.routes.repositories import router as repositories_router
from app.core.config import Settings, get_settings
from app.rag.generator import Generator
from app.services.auth_service import AuthService
from app.services.repository_service import RepositoryService
from app.services.service_factory import (
    build_auth_service,
    build_repository_service,
)


def create_app(
    generator: Generator | None = None,
    settings: Settings | None = None,
    service: RepositoryService | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(
        title="Codebase Assistant",
        description="Ask questions about a codebase using retrieval-augmented generation.",
        version="0.3.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    auth_service: AuthService
    if service is None:
        service, engine, session_factory = build_repository_service(
            settings,
            generator=generator,
        )
        app.state.engine = engine
        auth_service = build_auth_service(session_factory, settings)
    else:
        if generator is not None:
            # Convenience for tests that pass an already-built service.
            service._generator = generator  # noqa: SLF001
        auth_service = AuthService(
            session_factory=service._session_factory,  # noqa: SLF001
            token_ttl_days=settings.auth_token_ttl_days,
        )

    app.state.repository_service = service
    app.state.auth_service = auth_service
    app.state.settings = settings

    app.include_router(health_router)
    app.include_router(about_router)
    app.include_router(auth_router)
    app.include_router(repositories_router)
    app.include_router(chat_router)
    return app


app = create_app()
