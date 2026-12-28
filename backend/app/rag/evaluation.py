from dataclasses import dataclass
from typing import Callable

from app.rag.chunker import CodeChunk
from app.rag.hybrid import HybridRetriever
from app.rag.retriever import BM25Retriever


@dataclass
class RetrievalMetrics:
    mode: str
    recall_at_k: float
    mrr: float
    queries: int


def evaluate_search_function(
    mode: str,
    search: Callable[[str, int], list[tuple[CodeChunk, float]]],
    dataset: list[dict],
    k: int = 5,
) -> RetrievalMetrics:
    if not dataset:
        return RetrievalMetrics(mode=mode, recall_at_k=0.0, mrr=0.0, queries=0)

    hits = 0
    reciprocal_rank_sum = 0.0

    for item in dataset:
        question = item["question"]
        expected_paths = set(item["expected_paths"])
        results = search(question, k)

        paths = [chunk.path for chunk, _score in results]
        hit = any(path in expected_paths for path in paths)
        if hit:
            hits += 1

        for rank, path in enumerate(paths, start=1):
            if path in expected_paths:
                reciprocal_rank_sum += 1.0 / rank
                break

    total = len(dataset)
    return RetrievalMetrics(
        mode=mode,
        recall_at_k=hits / total,
        mrr=reciprocal_rank_sum / total,
        queries=total,
    )


def evaluate_retrievers(
    chunks: list[CodeChunk],
    dataset: list[dict],
    embedder,
    vector_store,
    repository_id: int = 0,
    k: int = 5,
) -> list[RetrievalMetrics]:
    bm25 = BM25Retriever()
    bm25.add_chunks(chunks)

    vector_store.upsert(
        repository_id,
        chunks,
        embedder.embed([f"{chunk.path}\n{chunk.text}" for chunk in chunks]),
    )

    hybrid = HybridRetriever(
        chunks=chunks,
        embedder=embedder,
        vector_store=vector_store,
        repository_id=repository_id,
    )

    return [
        evaluate_search_function(
            "bm25",
            lambda query, limit: bm25.search(query, k=limit),
            dataset,
            k=k,
        ),
        evaluate_search_function(
            "vector",
            lambda query, limit: vector_store.search(
                repository_id,
                embedder.embed([query])[0],
                k=limit,
            ),
            dataset,
            k=k,
        ),
        evaluate_search_function(
            "hybrid+rerank",
            lambda query, limit: hybrid.search(query, k=limit),
            dataset,
            k=k,
        ),
    ]
