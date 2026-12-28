from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl, model_validator


class RepositoryCreate(BaseModel):
    local_path: str | None = None
    github_url: HttpUrl | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "RepositoryCreate":
        if bool(self.local_path) == bool(self.github_url):
            raise ValueError(
                "Provide exactly one of 'local_path' or 'github_url'"
            )

        if self.local_path is not None and not self.local_path.strip():
            raise ValueError("'local_path' must not be empty")

        return self


class RepositoryResponse(BaseModel):
    id: int
    name: str
    source: str
    source_type: str = "local"
    status: str = "ready"
    files_count: int
    chunks_count: int
    error: str | None = None
    created_at: datetime | None = None


class RepositoryListResponse(BaseModel):
    repositories: list[RepositoryResponse] = Field(default_factory=list)


class SourceChunkResponse(BaseModel):
    start_line: int
    end_line: int
    text: str
    highlighted: bool


class SourceViewResponse(BaseModel):
    repository_id: int
    repository_name: str
    path: str
    language: str
    start_line: int
    end_line: int
    chunks: list[SourceChunkResponse]
