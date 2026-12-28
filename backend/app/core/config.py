from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./codebase_assistant.db"

    qdrant_url: str | None = None
    qdrant_collection: str = "code_chunks"

    redis_url: str = "redis://localhost:6379/0"
    use_celery: bool = False

    embedding_provider: str = "hashing"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # Free fast hosted LLM defaults (Pollinations, no API key needed).
    generator_provider: str = "openai_compatible"
    generator_model: str = "@cf/qwen/qwen2.5-coder-32b-instruct"
    generator_max_tokens: int = 300
    generator_timeout_seconds: float = 60.0
    cloudflare_account_id: str | None = None
    cloudflare_api_token: str | None = None
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    openai_compat_api_key: str | None = "not-needed"
    openai_compat_base_url: str | None = "https://text.pollinations.ai/openai"
    openai_compat_model: str = "openai-fast"

    chunk_size: int = 500
    default_top_k: int = 3

    # Guardrails for Render's 512 MB free instance and Neon's 1 GB free storage.
    max_repository_files: int = 1000
    max_repository_chunks: int = 3000
    max_repository_bytes: int = 25_000_000
    max_file_bytes: int = 1_000_000

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    allow_local_repositories: bool = True
    auth_token_ttl_days: int = 30
    frontend_dist: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
