from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.database.connection import create_session_factory, init_db
from app.rag.embeddings import build_embedder
from app.rag.generator import (
    Generator,
    GroqGenerator,
    OpenAICompatibleGenerator,
    QwenGenerator,
    WorkersAIGenerator,
)
from app.rag.vector_store import InMemoryVectorStore, QdrantVectorStore
from app.services.auth_service import AuthService
from app.services.repository_service import RepositoryService


def build_vector_store(settings: Settings, dimension: int):
    if settings.qdrant_url:
        return QdrantVectorStore(
            url=settings.qdrant_url,
            collection_name=settings.qdrant_collection,
            dimension=dimension,
        )
    return InMemoryVectorStore()


def build_generator(settings: Settings) -> Generator:
    provider = settings.generator_provider.lower()
    if provider in {"workers_ai", "workers-ai", "cloudflare"}:
        return WorkersAIGenerator(
            account_id=settings.cloudflare_account_id,
            api_token=settings.cloudflare_api_token,
            model_name=settings.generator_model,
            max_new_tokens=settings.generator_max_tokens,
            timeout_seconds=settings.generator_timeout_seconds,
        )
    if provider in {"groq"}:
        return GroqGenerator(
            api_key=settings.groq_api_key,
            model_name=settings.groq_model,
            max_new_tokens=settings.generator_max_tokens,
            timeout_seconds=settings.generator_timeout_seconds,
        )
    if provider in {"openai_compatible", "openai-compatible", "compatible", "github", "github_models", "gemini", "openrouter"}:
        default_urls = {
            "github": "https://models.github.ai/inference/chat/completions",
            "github_models": "https://models.github.ai/inference/chat/completions",
            "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            "openrouter": "https://openrouter.ai/api/v1/chat/completions",
        }
        base_url = settings.openai_compat_base_url or default_urls.get(provider)
        if not base_url:
            raise ValueError(
                "OPENAI_COMPAT_BASE_URL is required for the openai_compatible provider."
            )
        return OpenAICompatibleGenerator(
            api_key=settings.openai_compat_api_key,
            base_url=base_url,
            model_name=settings.openai_compat_model,
            max_new_tokens=settings.generator_max_tokens,
            timeout_seconds=settings.generator_timeout_seconds,
            service_name=provider.replace("_", " ").title(),
        )
    if provider in {"local", "qwen", "transformers"}:
        return QwenGenerator(
            model_name=settings.generator_model,
            max_new_tokens=settings.generator_max_tokens,
        )
    raise ValueError(f"Unknown generator provider: {settings.generator_provider}")


def build_repository_service(
    settings: Settings | None = None,
    generator: Generator | None = None,
) -> tuple[RepositoryService, Engine, sessionmaker[Session]]:
    settings = settings or get_settings()

    engine, session_factory = create_session_factory(settings.database_url)
    init_db(engine)

    embedder = build_embedder(
        provider=settings.embedding_provider,
        dimension=settings.embedding_dim,
        model_name=settings.embedding_model,
    )
    vector_store = build_vector_store(settings, embedder.dimension)

    service = RepositoryService(
        session_factory=session_factory,
        embedder=embedder,
        vector_store=vector_store,
        generator=generator,
        generator_factory=(None if generator is not None else lambda: build_generator(settings)),
        chunk_size=settings.chunk_size,
        default_k=settings.default_top_k,
        max_repository_files=settings.max_repository_files,
        max_repository_chunks=settings.max_repository_chunks,
        max_repository_bytes=settings.max_repository_bytes,
        max_file_bytes=settings.max_file_bytes,
    )
    return service, engine, session_factory


def build_auth_service(session_factory: sessionmaker[Session], settings: Settings) -> AuthService:
    return AuthService(session_factory=session_factory, token_ttl_days=settings.auth_token_ttl_days)
