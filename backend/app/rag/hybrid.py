import re

from app.rag.chunker import CodeChunk
from app.rag.embeddings import Embedder
from app.rag.retriever import BM25Retriever
from app.rag.vector_store import VectorStore

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _token_set(text: str) -> set[str]:
    return {token.lower() for token in _TOKEN_RE.findall(text)}


def rerank_chunks(
    query: str,
    candidates: list[tuple[CodeChunk, float]],
) -> list[tuple[CodeChunk, float]]:
    """Lightweight reranker that boosts exact token overlap with the query."""
    query_tokens = _token_set(query)
    if not query_tokens:
        return candidates

    reranked: list[tuple[CodeChunk, float]] = []
    for chunk, fused_score in candidates:
        doc_tokens = _token_set(f"{chunk.path}\n{chunk.text}")
        overlap = len(query_tokens & doc_tokens) / len(query_tokens)
        reranked.append((chunk, fused_score + 0.01 * overlap))

    reranked.sort(key=lambda item: item[1], reverse=True)
    return reranked


def reciprocal_rank_fusion(
    ranked_lists: list[list[tuple[CodeChunk, float]]],
    rrf_k: int = 60,
) -> list[tuple[CodeChunk, float]]:
    """Fuse ranked result lists with Reciprocal Rank Fusion."""
    fused: dict[tuple[str, int, int, str], list] = {}

    for results in ranked_lists:
        for rank, (chunk, _score) in enumerate(results, start=1):
            key = (chunk.path, chunk.start_line, chunk.end_line, chunk.text)
            contribution = 1.0 / (rrf_k + rank)
            if key in fused:
                fused[key][1] += contribution
            else:
                fused[key] = [chunk, contribution]

    combined = [
        (chunk, score) for chunk, score in fused.values()
    ]
    combined.sort(key=lambda item: item[1], reverse=True)
    return combined


class HybridRetriever:
    """Combines BM25 lexical search, vector search, and reranking."""

    def __init__(
        self,
        chunks: list[CodeChunk],
        embedder: Embedder,
        vector_store: VectorStore,
        repository_id: int,
        use_rerank: bool = True,
    ) -> None:
        self._chunks = chunks
        self._embedder = embedder
        self._vector_store = vector_store
        self._repository_id = repository_id
        self._use_rerank = use_rerank

        self._bm25 = BM25Retriever()
        self._bm25.add_chunks(chunks)

    def search(
        self,
        query: str,
        k: int = 5,
    ) -> list[tuple[CodeChunk, float]]:
        if not self._chunks or k <= 0:
            return []

        candidate_k = max(k * 2, k)
        bm25_results = self._bm25.search(query, k=candidate_k)
        query_embedding = self._embedder.embed([query])[0]
        vector_results = self._vector_store.search(
            self._repository_id,
            query_embedding,
            k=candidate_k,
        )

        fused = reciprocal_rank_fusion([bm25_results, vector_results])
        if self._use_rerank:
            fused = rerank_chunks(query, fused)

        return fused[:k]
