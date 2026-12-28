from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.rag.context import Source


class ChatRequest(BaseModel):
    repository_id: int = Field(ge=1)
    question: str = Field(min_length=1, max_length=4000)
    k: int = Field(default=5, ge=1, le=20)
    conversation_id: int | None = Field(default=None, ge=1)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Question must not be empty")
        return stripped


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    conversation_id: int


class ConversationMessageResponse(BaseModel):
    id: int
    role: str
    content: str
    sources: list[Source] | None = None
    created_at: datetime


class ConversationResponse(BaseModel):
    id: int
    repository_id: int
    created_at: datetime
    messages: list[ConversationMessageResponse] = Field(default_factory=list)
