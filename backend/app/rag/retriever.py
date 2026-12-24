import re

import bm25s

from app.rag.chunker import CodeChunk

_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")


def _prepare_code(text: str) -> str:
    """Make code identifiers easier to match as words."""
    text = _CAMEL_RE.sub(r"\1 \2", text)
    return text.replace("_", " ")


class BM25Retriever:
    """In-memory BM25 lexical retriever backed by bm25s."""

    def __init__(self) -> None:
        self._chunks: list[CodeChunk] = []
        self._bm25 = bm25s.BM25()

    def add_chunks(self, chunks: list[CodeChunk]) -> None:
        """Add code chunks and rebuild the BM25 index."""
        if not chunks:
            return

        self._chunks.extend(chunks)
        texts = [
            _prepare_code(f"{chunk.path}\n{chunk.text}")
            for chunk in self._chunks
        ]
        corpus_tokens = bm25s.tokenize(
            texts,
            stopwords="en",
            show_progress=False,
        )
        self._bm25 = bm25s.BM25()
        self._bm25.index(corpus_tokens, show_progress=False)

    def search(self, query: str, k: int = 5) -> list[tuple[CodeChunk, float]]:
        """Return the top k chunks with BM25 scores."""
        if not self._chunks or k <= 0:
            return []

        query_tokens = bm25s.tokenize(
            _prepare_code(query),
            stopwords="en",
            show_progress=False,
        )
        results, scores = self._bm25.retrieve(
            query_tokens,
            k=min(k, len(self._chunks)),
            show_progress=False,
        )

        return [
            (self._chunks[int(doc_id)], float(score))
            for doc_id, score in zip(results[0], scores[0])
            if float(score) > 0
        ]
