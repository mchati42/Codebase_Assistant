from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.api.dependencies import get_current_user, get_repository_service
from app.rag.context import Source
from app.rag.generator import GeneratorError
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationMessageResponse,
    ConversationResponse,
)
from app.services.auth_service import UserRecord
from app.services.repository_service import (
    InvalidConversationError,
    RepositoryNotFoundError,
    RepositoryNotReadyError,
    RepositoryService,
)

router = APIRouter()


def _conversation_to_response(conversation) -> ConversationResponse:
    return ConversationResponse(
        id=conversation.id,
        repository_id=conversation.repository_id,
        created_at=conversation.created_at,
        messages=[
            ConversationMessageResponse(
                id=message.id,
                role=message.role,
                content=message.content,
                sources=[Source(**source) for source in message.sources]
                if message.sources
                else None,
                created_at=message.created_at,
            )
            for message in conversation.messages
        ],
    )


@router.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> ChatResponse:
    try:
        result = service.ask(
            repository_id=request.repository_id,
            question=request.question,
            k=request.k,
            conversation_id=request.conversation_id,
            user_id=user.id,
        )
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RepositoryNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidConversationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except GeneratorError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return ChatResponse(
        answer=result.answer,
        sources=result.sources,
        conversation_id=result.conversation_id,
    )


@router.get(
    "/repositories/{repository_id}/conversations",
    response_model=list[ConversationResponse],
)
def list_repository_conversations(
    repository_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> list[ConversationResponse]:
    try:
        conversations = service.list_conversations(
            repository_id,
            user_id=user.id,
        )
    except RepositoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return [_conversation_to_response(c) for c in conversations]


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
)
def get_conversation(
    conversation_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> ConversationResponse:
    try:
        conversation = service.get_conversation(
            conversation_id,
            user_id=user.id,
        )
    except InvalidConversationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return _conversation_to_response(conversation)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[ConversationMessageResponse],
)
def get_conversation_messages(
    conversation_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> list[ConversationMessageResponse]:
    try:
        conversation = service.get_conversation(
            conversation_id,
            user_id=user.id,
        )
    except InvalidConversationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return _conversation_to_response(conversation).messages


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: int,
    user: UserRecord = Depends(get_current_user),
    service: RepositoryService = Depends(get_repository_service),
) -> Response:
    try:
        service.delete_conversation(conversation_id, user_id=user.id)
    except InvalidConversationError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
