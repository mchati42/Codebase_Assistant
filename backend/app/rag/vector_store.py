from typing import Protocol
from uuid import NAMESPACE_URL, uuid5

import numpy as np

from app.rag.chunker import CodeChunk
from app.rag.embeddings import cosine_similarity


class VectorStore(Protocol):
    def upsert(
        self,
        repository_id: int,
        chunks: list[CodeChunk],
        embeddings: list[list[float]],
    ) -> None:
        ...

    def search(
        self,
        repository_id: int,
        query_embedding: list[float],
        k: int = 5,
    ) -> list[tuple[CodeChunk, float]]:
        ...

    def delete_repository(self, repository_id: int) -> None:
        ...


class InMemoryVectorStore:
    """Simple in-process vector store for development and tests."""

    def __init__(self) -> None:
        self._items: dict[int, list[tuple[CodeChunk, list[float]]]] = {}

    def upsert(
        self,
        repository_id: int,
        chunks: list[CodeChunk],
        embeddings: list[list[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")
        self._items[repository_id] = [
            (chunk, embedding)
            for chunk, embedding in zip(chunks, embeddings)
        ]

    def search(
        self,
        repository_id: int,
        query_embedding: list[float],
        k: int = 5,
    ) -> list[tuple[CodeChunk, float]]:
        items = self._items.get(repository_id, [])
        if not items or k <= 0:
            return []

        chunks = [chunk for chunk, _embedding in items]
        embeddings = [embedding for _chunk, embedding in items]
        scores = cosine_similarity(query_embedding, embeddings)
        order = np.argsort(-scores)[: min(k, len(items))]

        return [
            (chunks[int(index)], float(scores[int(index)]))
            for index in order
            if float(scores[int(index)]) > 0
        ]

    def delete_repository(self, repository_id: int) -> None:
        self._items.pop(repository_id, None)


class QdrantVectorStore:
    """Qdrant-backed vector store using one shared collection + repo filter."""

    def __init__(
        self,
        url: str | None,
        collection_name: str = "code_chunks",
        dimension: int = 384,
        client=None,
    ) -> None:
        self._url = url
        self._collection_name = collection_name
        self._dimension = dimension
        self._client = client
        self._collection_ready = False

    def _get_client(self):
        if self._client is None:
            from qdrant_client import QdrantClient

            self._client = QdrantClient(url=self._url or ":memory:")

        if not self._collection_ready:
            from qdrant_client.models import Distance, VectorParams

            if not self._client.collection_exists(self._collection_name):
                self._client.create_collection(
                    collection_name=self._collection_name,
                    vectors_config=VectorParams(
                        size=self._dimension,
                        distance=Distance.COSINE,
                    ),
                )
            self._collection_ready = True

        return self._client

    @staticmethod
    def _point_id(
        repository_id: int,
        chunk: CodeChunk,
        index: int,
    ) -> str:
        key = (
            f"{repository_id}:{chunk.path}:{chunk.start_line}:"
            f"{chunk.end_line}:{index}"
        )
        return str(uuid5(NAMESPACE_URL, key))

    def upsert(
        self,
        repository_id: int,
        chunks: list[CodeChunk],
        embeddings: list[list[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")

        from qdrant_client.models import PointStruct

        client = self._get_client()
        points = [
            PointStruct(
                id=self._point_id(repository_id, chunk, index),
                vector=embedding,
                payload={
                    "repository_id": repository_id,
                    "path": chunk.path,
                    "language": chunk.language,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "text": chunk.text,
                },
            )
            for index, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        if points:
            client.upsert(
                collection_name=self._collection_name,
                points=points,
                wait=True,
            )

    def search(
        self,
        repository_id: int,
        query_embedding: list[float],
        k: int = 5,
    ) -> list[tuple[CodeChunk, float]]:
        if k <= 0:
            return []

        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = self._get_client()
        response = client.query_points(
            collection_name=self._collection_name,
            query=query_embedding,
            query_filter=Filter(
                must=[
                    FieldCondition(
                        key="repository_id",
                        match=MatchValue(value=repository_id),
                    )
                ]
            ),
            limit=k,
            with_payload=True,
        )

        results: list[tuple[CodeChunk, float]] = []
        for point in response.points:
            payload = point.payload or {}
            chunk = CodeChunk(
                path=str(payload.get("path", "")),
                language=str(payload.get("language", "text")),
                start_line=int(payload.get("start_line", 1)),
                end_line=int(payload.get("end_line", 1)),
                text=str(payload.get("text", "")),
            )
            results.append((chunk, float(point.score)))
        return results

    def delete_repository(self, repository_id: int) -> None:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = self._get_client()
        client.delete(
            collection_name=self._collection_name,
            points_selector=Filter(
                must=[
                    FieldCondition(
                        key="repository_id",
                        match=MatchValue(value=repository_id),
                    )
                ]
            ),
            wait=True,
        )
