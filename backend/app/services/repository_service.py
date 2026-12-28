from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Callable

import re
import shutil

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, sessionmaker

from app.database.models import (
    CodeChunkRecord,
    Conversation,
    Message,
    Repository,
)
from app.rag.chunker import CodeChunk, chunk_file
from app.rag.context import Source, build_context, build_prompt, chunks_to_sources
from app.rag.embeddings import Embedder, HashingEmbedder
from app.rag.generator import Generator
from app.rag.hybrid import HybridRetriever
from app.rag.loader import iter_source_files
from app.rag.vector_store import InMemoryVectorStore, VectorStore
from app.services.github_service import (
    RepositoryCloneError,
    clone_github_repository,
    validate_github_url,
)

NOT_ENOUGH_INFORMATION = "Not enough information."

_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_CITATION_RE = re.compile(r"\[(\d+)\]")
_QUESTION_STOPWORDS = {
    "a", "about", "an", "and", "are", "at", "be", "by", "can", "could",
    "did", "do", "does", "for", "from", "give", "has", "have", "here", "how",
    "i", "in", "is", "it", "its", "me", "my", "of", "on", "or", "please",
    "show", "tell", "that", "the", "their", "them", "then", "there", "these",
    "they", "this", "those", "to", "use", "used", "using", "was", "we",
    "were", "what", "when", "where", "which", "who", "why", "will", "with",
    "would", "you", "your",
}


def _tokens(text: str) -> set[str]:
    text = _CAMEL_RE.sub(r"\1 \2", text).replace("_", " ")
    return {token.lower() for token in _TOKEN_RE.findall(text)}


def _tokens_match(left: str, right: str) -> bool:
    if left == right:
        return True
    if min(len(left), len(right)) < 4:
        return False
    return left.startswith(right) or right.startswith(left)


def _filter_relevant_chunks(
    question: str,
    chunks: list[CodeChunk],
) -> list[CodeChunk]:
    """Drop chunks that share no meaningful term with the question."""
    query_tokens = _tokens(question) - _QUESTION_STOPWORDS
    if not query_tokens:
        return chunks

    relevant: list[CodeChunk] = []
    for chunk in chunks:
        chunk_tokens = _tokens(f"{chunk.path}\n{chunk.text}")
        if any(
            _tokens_match(query_token, chunk_token)
            for query_token in query_tokens
            for chunk_token in chunk_tokens
        ):
            relevant.append(chunk)
    return relevant


def _cited_sources(answer: str, chunks: list[CodeChunk]) -> list[Source]:
    """Return only sources referenced by the answer, or all if uncited."""
    cited_indexes: list[int] = []
    for match in _CITATION_RE.finditer(answer):
        index = int(match.group(1))
        if 1 <= index <= len(chunks) and index not in cited_indexes:
            cited_indexes.append(index)
    if not cited_indexes:
        return chunks_to_sources(chunks)
    return chunks_to_sources([chunks[index - 1] for index in cited_indexes])


class RepositoryServiceError(Exception):
    """Base error for repository service operations."""


class InvalidRepositoryError(RepositoryServiceError):
    """Raised when a repository cannot be indexed."""


class RepositoryNotFoundError(RepositoryServiceError):
    """Raised when a repository id does not exist."""


class RepositoryNotReadyError(RepositoryServiceError):
    """Raised when a repository is still indexing or failed."""


class InvalidConversationError(RepositoryServiceError):
    """Raised when a conversation cannot be found for a repository."""


class SourceNotFoundError(RepositoryServiceError):
    """Raised when persisted source content cannot be found."""


@dataclass
class RepositoryRecord:
    id: int
    source: str
    source_type: str
    status: str
    files_count: int
    chunks_count: int
    error: str | None
    created_at: datetime


@dataclass
class ChatResult:
    answer: str
    sources: list[Source]
    conversation_id: int


@dataclass
class ConversationMessageRecord:
    id: int
    role: str
    content: str
    sources: list[dict] | None
    created_at: datetime


@dataclass
class ConversationRecord:
    id: int
    repository_id: int
    created_at: datetime
    messages: list[ConversationMessageRecord]


def collect_chunks(
    root: Path,
    chunk_size: int = 500,
    max_files: int = 1000,
    max_chunks: int = 3000,
    max_total_bytes: int = 25_000_000,
    max_file_bytes: int = 1_000_000,
) -> tuple[int, list[CodeChunk]]:
    """Load, chunk, and count source files from a repository directory.

    Limits keep indexing inside Render's free-instance memory budget and
    prevent huge repositories from exhausting Neon storage or request time.
    """
    root = Path(root).expanduser().resolve()
    if not root.exists():
        raise InvalidRepositoryError(f"Repository path does not exist: {root}")
    if not root.is_dir():
        raise InvalidRepositoryError(
            f"Repository path is not a directory: {root}"
        )

    chunks: list[CodeChunk] = []
    files_count = 0
    total_bytes = 0
    for rel_path in iter_source_files(root):
        file_path = root / rel_path
        try:
            file_size = file_path.stat().st_size
        except OSError:
            continue
        if file_size > max_file_bytes:
            continue
        total_bytes += file_size
        if total_bytes > max_total_bytes:
            raise InvalidRepositoryError(
                "Repository is too large to index. "
                f"The source size limit is {max_total_bytes // 1_000_000} MB."
            )
        files_count += 1
        if files_count > max_files:
            raise InvalidRepositoryError(
                f"Repository has too many source files. Limit: {max_files}."
            )
        chunks.extend(chunk_file(rel_path, root, chunk_size=chunk_size))
        if len(chunks) > max_chunks:
            raise InvalidRepositoryError(
                f"Repository produces too many code chunks. Limit: {max_chunks}."
            )

    return files_count, chunks


class RepositoryService:
    """Persistent repository index and RAG question-answering service."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        embedder: Embedder | None = None,
        vector_store: VectorStore | None = None,
        generator: Generator | None = None,
        generator_factory: Callable[[], Generator] | None = None,
        clone_repository: Callable[[str], Path] = clone_github_repository,
        chunk_size: int = 500,
        default_k: int = 5,
        max_repository_files: int = 1000,
        max_repository_chunks: int = 3000,
        max_repository_bytes: int = 25_000_000,
        max_file_bytes: int = 1_000_000,
    ) -> None:
        self._session_factory = session_factory
        self._embedder = embedder or HashingEmbedder()
        self._vector_store = vector_store or InMemoryVectorStore()
        self._generator = generator
        self._generator_factory = generator_factory
        self._clone_repository = clone_repository
        self._chunk_size = chunk_size
        self._default_k = default_k
        self._max_repository_files = max_repository_files
        self._max_repository_chunks = max_repository_chunks
        self._max_repository_bytes = max_repository_bytes
        self._max_file_bytes = max_file_bytes
        self._generator_lock = Lock()

    def _get_generator(self) -> Generator:
        from app.rag.generator import GeneratorError

        with self._generator_lock:
            if self._generator is None:
                if self._generator_factory is None:
                    raise GeneratorError(
                        "No answer generator is configured.",
                        unavailable=True,
                    )
                self._generator = self._generator_factory()
            return self._generator

    @staticmethod
    def _to_record(repository: Repository) -> RepositoryRecord:
        return RepositoryRecord(
            id=repository.id,
            source=repository.source,
            source_type=repository.source_type,
            status=repository.status,
            files_count=repository.files_count,
            chunks_count=repository.chunks_count,
            error=repository.error,
            created_at=repository.created_at,
        )

    def register_repository(
        self,
        local_path: str | None = None,
        github_url: str | None = None,
        defer: bool = False,
        user_id: int | None = None,
    ) -> RepositoryRecord:
        """Create a repository record (validating its source) and optionally index it."""
        if local_path is not None:
            source = local_path
            source_type = "local"
            path = Path(local_path).expanduser().resolve()
            if not path.exists():
                raise InvalidRepositoryError(
                    f"Repository path does not exist: {path}"
                )
            if not path.is_dir():
                raise InvalidRepositoryError(
                    f"Repository path is not a directory: {path}"
                )
        elif github_url is not None:
            source = github_url
            source_type = "github"
            try:
                validate_github_url(github_url)
            except RepositoryCloneError as exc:
                raise InvalidRepositoryError(str(exc)) from exc
        else:
            raise InvalidRepositoryError(
                "A local_path or github_url is required"
            )

        with self._session_factory() as session:
            repository = Repository(
                source=source,
                source_type=source_type,
                status="pending",
                user_id=user_id,
            )
            session.add(repository)
            session.commit()
            session.refresh(repository)
            record = self._to_record(repository)

        if defer:
            return record

        try:
            return self.index_repository(record.id)
        except Exception:
            self._delete_record_quietly(record.id)
            raise

    def create_repository(
        self,
        local_path: str | None = None,
        github_url: str | None = None,
        defer: bool = False,
        user_id: int | None = None,
    ) -> RepositoryRecord:
        return self.register_repository(
            local_path=local_path,
            github_url=github_url,
            defer=defer,
            user_id=user_id,
        )

    def _delete_record_quietly(self, repository_id: int) -> None:
        try:
            with self._session_factory() as session:
                repository = session.get(Repository, repository_id)
                if repository is not None:
                    session.delete(repository)
                    session.commit()
        except Exception:
            pass

    def _mark_failed(self, repository_id: int, message: str) -> None:
        with self._session_factory() as session:
            repository = session.get(Repository, repository_id)
            if repository is not None:
                repository.status = "failed"
                repository.error = message
                session.commit()

    def index_repository(self, repository_id: int) -> RepositoryRecord:
        """Load, chunk, embed, and index a registered repository."""
        with self._session_factory() as session:
            repository = session.get(Repository, repository_id)
            if repository is None:
                raise RepositoryNotFoundError(
                    f"Repository {repository_id} was not found"
                )
            repository.status = "indexing"
            repository.error = None
            session.commit()
            source_type = repository.source_type
            source = repository.source

        cleanup_path: Path | None = None
        try:
            if source_type == "github":
                root = self._clone_repository(source)
                cleanup_path = root.parent
            else:
                root = Path(source).expanduser()

            files_count, chunks = collect_chunks(
                root,
                chunk_size=self._chunk_size,
                max_files=self._max_repository_files,
                max_chunks=self._max_repository_chunks,
                max_total_bytes=self._max_repository_bytes,
                max_file_bytes=self._max_file_bytes,
            )
            if files_count == 0:
                raise InvalidRepositoryError(
                    f"No supported source files found in repository: {root}"
                )

            embeddings = self._embedder.embed(
                [f"{chunk.path}\n{chunk.text}" for chunk in chunks]
            )

            self._vector_store.delete_repository(repository_id)
            self._vector_store.upsert(repository_id, chunks, embeddings)

            with self._session_factory() as session:
                repository = session.get(Repository, repository_id)
                if repository is None:
                    raise RepositoryNotFoundError(
                        f"Repository {repository_id} was not found"
                    )

                existing = session.scalars(
                    select(CodeChunkRecord).where(
                        CodeChunkRecord.repository_id == repository_id
                    )
                ).all()
                for record in existing:
                    session.delete(record)
                session.flush()

                for chunk, embedding in zip(chunks, embeddings):
                    session.add(
                        CodeChunkRecord(
                            repository_id=repository_id,
                            path=chunk.path,
                            language=chunk.language,
                            start_line=chunk.start_line,
                            end_line=chunk.end_line,
                            text=chunk.text,
                            embedding=embedding,
                        )
                    )

                previous_checkout = repository.checkout_path
                repository.status = "ready"
                repository.files_count = files_count
                repository.chunks_count = len(chunks)
                repository.error = None
                repository.checkout_path = (
                    str(cleanup_path) if cleanup_path is not None else None
                )
                session.commit()
                session.refresh(repository)
                record = self._to_record(repository)

            if (
                cleanup_path is not None
                and previous_checkout
                and previous_checkout != str(cleanup_path)
            ):
                shutil.rmtree(previous_checkout, ignore_errors=True)
            return record
        except Exception as exc:
            if cleanup_path is not None:
                shutil.rmtree(cleanup_path, ignore_errors=True)
            message = (
                str(exc)
                if isinstance(exc, RepositoryServiceError)
                else f"Failed to index repository: {exc}"
            )
            try:
                self._mark_failed(repository_id, message)
            except Exception:
                pass
            if isinstance(exc, RepositoryServiceError):
                raise
            raise InvalidRepositoryError(message) from exc

    def list_repositories(self, user_id: int | None = None) -> list[RepositoryRecord]:
        with self._session_factory() as session:
            query = select(Repository).order_by(Repository.id)
            if user_id is not None:
                query = query.where(Repository.user_id == user_id)
            repositories = session.scalars(query).all()
            return [self._to_record(repository) for repository in repositories]

    def get_repository(
        self,
        repository_id: int,
        user_id: int | None = None,
    ) -> RepositoryRecord:
        with self._session_factory() as session:
            repository = session.get(Repository, repository_id)
            if repository is None or (
                user_id is not None and repository.user_id != user_id
            ):
                raise RepositoryNotFoundError(
                    f"Repository {repository_id} was not found"
                )
            return self._to_record(repository)

    def delete_repository(
        self,
        repository_id: int,
        user_id: int | None = None,
    ) -> None:
        with self._session_factory() as session:
            repository = session.get(Repository, repository_id)
            if repository is None or (
                user_id is not None and repository.user_id != user_id
            ):
                raise RepositoryNotFoundError(
                    f"Repository {repository_id} was not found"
                )
            checkout_path = repository.checkout_path
            session.delete(repository)
            session.commit()

        try:
            self._vector_store.delete_repository(repository_id)
        except Exception:
            pass

        if checkout_path:
            shutil.rmtree(checkout_path, ignore_errors=True)

    def _load_chunks_with_embeddings(
        self,
        repository_id: int,
    ) -> tuple[list[CodeChunk], list[list[float]]]:
        with self._session_factory() as session:
            rows = session.scalars(
                select(CodeChunkRecord)
                .where(CodeChunkRecord.repository_id == repository_id)
                .order_by(CodeChunkRecord.id)
            ).all()

            chunks: list[CodeChunk] = []
            embeddings: list[list[float]] = []
            for row in rows:
                chunks.append(
                    CodeChunk(
                        path=row.path,
                        language=row.language,
                        start_line=row.start_line,
                        end_line=row.end_line,
                        text=row.text,
                    )
                )
                if row.embedding is None:
                    embeddings.append(
                        self._embedder.embed([f"{row.path}\n{row.text}"])[0]
                    )
                else:
                    embeddings.append([float(value) for value in row.embedding])

            return chunks, embeddings

    def _build_retriever(self, repository_id: int) -> HybridRetriever:
        chunks, embeddings = self._load_chunks_with_embeddings(repository_id)

        if isinstance(self._vector_store, InMemoryVectorStore):
            # Rebuild from persisted embeddings so restarts still work.
            store: VectorStore = InMemoryVectorStore()
            store.upsert(repository_id, chunks, embeddings)
        else:
            store = self._vector_store

        return HybridRetriever(
            chunks=chunks,
            embedder=self._embedder,
            vector_store=store,
            repository_id=repository_id,
        )

    def _ensure_ready(
        self,
        repository_id: int,
        user_id: int | None = None,
    ) -> RepositoryRecord:
        repository = self.get_repository(repository_id, user_id=user_id)
        if repository.status == "failed":
            raise RepositoryNotReadyError(
                f"Repository {repository_id} failed to index: "
                f"{repository.error or 'unknown error'}"
            )
        if repository.status != "ready":
            raise RepositoryNotReadyError(
                f"Repository {repository_id} is not ready "
                f"(status: {repository.status})"
            )
        return repository

    def ask(
        self,
        repository_id: int,
        question: str,
        k: int | None = None,
        conversation_id: int | None = None,
        user_id: int | None = None,
    ) -> ChatResult:
        """Answer a question using only retrieved chunks from a repository."""
        self._ensure_ready(repository_id, user_id=user_id)
        top_k = self._default_k if k is None else k

        history = (
            self._get_conversation_history(
                conversation_id,
                repository_id=repository_id,
                user_id=user_id,
            )
            if conversation_id is not None
            else []
        )

        retriever = self._build_retriever(repository_id)
        results = retriever.search(question, k=top_k)
        top_chunks = [
            chunk for chunk, _score in results
        ]
        if top_chunks:
            relevant_chunks = _filter_relevant_chunks(question, top_chunks)
            # Follow-up questions can be elliptical ("what about that?"); if
            # there is prior context, fall back to retrieved chunks instead of
            # refusing purely on lexical overlap.
            if relevant_chunks or history:
                top_chunks = relevant_chunks or top_chunks
            else:
                top_chunks = []

        if not top_chunks:
            answer = NOT_ENOUGH_INFORMATION
            sources: list[Source] = []
        else:
            context = build_context(top_chunks)
            prompt = build_prompt(question, context, history=history)
            answer = self._get_generator().generate(prompt)
            if "not enough information" in answer.lower():
                answer = NOT_ENOUGH_INFORMATION
                sources = []
            else:
                sources = _cited_sources(answer, top_chunks)

        saved_conversation_id = self._save_exchange(
            repository_id=repository_id,
            conversation_id=conversation_id,
            question=question,
            answer=answer,
            sources=sources,
            user_id=user_id,
        )

        return ChatResult(
            answer=answer,
            sources=sources,
            conversation_id=saved_conversation_id,
        )

    def _save_exchange(
        self,
        repository_id: int,
        conversation_id: int | None,
        question: str,
        answer: str,
        sources: list[Source],
        user_id: int | None = None,
    ) -> int:
        source_dicts = [source.model_dump() for source in sources]
        with self._session_factory() as session:
            if conversation_id is not None:
                conversation = session.get(Conversation, conversation_id)
                if (
                    conversation is None
                    or conversation.repository_id != repository_id
                    or (
                        user_id is not None
                        and conversation.user_id != user_id
                    )
                ):
                    raise InvalidConversationError(
                        f"Conversation {conversation_id} was not found "
                        f"for repository {repository_id}"
                    )
            else:
                conversation = Conversation(
                    repository_id=repository_id,
                    user_id=user_id,
                )
                session.add(conversation)
                session.flush()

            session.add(
                Message(
                    conversation_id=conversation.id,
                    role="user",
                    content=question,
                    sources=None,
                )
            )
            session.add(
                Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=answer,
                    sources=source_dicts,
                )
            )
            session.commit()
            return conversation.id

    def _get_conversation_history(
        self,
        conversation_id: int,
        repository_id: int,
        user_id: int | None = None,
    ) -> list[dict[str, str]]:
        """Load recent messages after verifying the conversation belongs to the user."""
        with self._session_factory() as session:
            conversation = session.get(Conversation, conversation_id)
            if (
                conversation is None
                or conversation.repository_id != repository_id
                or (user_id is not None and conversation.user_id != user_id)
            ):
                raise InvalidConversationError(
                    f"Conversation {conversation_id} was not found "
                    f"for repository {repository_id}"
                )
            messages = session.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.id.desc())
                .limit(6)
            ).all()
        return [
            {"role": message.role, "content": message.content}
            for message in reversed(messages)
        ]

    def get_conversation(
        self,
        conversation_id: int,
        user_id: int | None = None,
    ) -> ConversationRecord:
        with self._session_factory() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None or (
                user_id is not None and conversation.user_id != user_id
            ):
                raise InvalidConversationError(
                    f"Conversation {conversation_id} was not found"
                )
            return ConversationRecord(
                id=conversation.id,
                repository_id=conversation.repository_id,
                created_at=conversation.created_at,
                messages=[
                    ConversationMessageRecord(
                        id=message.id,
                        role=message.role,
                        content=message.content,
                        sources=message.sources,
                        created_at=message.created_at,
                    )
                    for message in conversation.messages
                ],
            )

    def list_conversations(
        self,
        repository_id: int,
        user_id: int | None = None,
    ) -> list[ConversationRecord]:
        self.get_repository(repository_id, user_id=user_id)
        with self._session_factory() as session:
            query = (
                select(Conversation)
                .where(Conversation.repository_id == repository_id)
                .order_by(Conversation.id)
            )
            if user_id is not None:
                query = query.where(Conversation.user_id == user_id)
            conversations = session.scalars(query).all()
            return [
                ConversationRecord(
                    id=conversation.id,
                    repository_id=conversation.repository_id,
                    created_at=conversation.created_at,
                    messages=[
                        ConversationMessageRecord(
                            id=message.id,
                            role=message.role,
                            content=message.content,
                            sources=message.sources,
                            created_at=message.created_at,
                        )
                        for message in conversation.messages
                    ],
                )
                for conversation in conversations
            ]

    def delete_conversation(
        self,
        conversation_id: int,
        user_id: int | None = None,
    ) -> None:
        with self._session_factory() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None or (
                user_id is not None and conversation.user_id != user_id
            ):
                raise InvalidConversationError(
                    f"Conversation {conversation_id} was not found"
                )
            session.delete(conversation)
            session.commit()

    def get_source_chunks(
        self,
        repository_id: int,
        path: str,
        start_line: int,
        end_line: int,
        user_id: int | None = None,
    ) -> tuple[str, str, list[dict]]:
        """Return persisted source chunks overlapping the requested line range."""
        repository = self.get_repository(repository_id, user_id=user_id)
        clean_path = path.strip().lstrip("/")
        if not clean_path or ".." in Path(clean_path).parts:
            raise SourceNotFoundError("Invalid source path")
        if start_line < 1 or end_line < start_line:
            raise SourceNotFoundError("Invalid source line range")

        with self._session_factory() as session:
            rows = session.scalars(
                select(CodeChunkRecord)
                .where(
                    CodeChunkRecord.repository_id == repository_id,
                    CodeChunkRecord.path == clean_path,
                    and_(
                        CodeChunkRecord.start_line <= end_line,
                        CodeChunkRecord.end_line >= start_line,
                    ),
                )
                .order_by(CodeChunkRecord.start_line, CodeChunkRecord.id)
            ).all()

        if not rows:
            raise SourceNotFoundError(
                "This source is not available. The repository may have been re-indexed."
            )

        chunks = []
        language = rows[0].language
        for row in rows:
            chunks.append(
                {
                    "start_line": row.start_line,
                    "end_line": row.end_line,
                    "text": row.text.strip("\r\n"),
                    "highlighted": (
                        row.start_line <= end_line and row.end_line >= start_line
                    ),
                }
            )
        return repository.source, language, chunks
