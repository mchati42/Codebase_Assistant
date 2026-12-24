import math
import re
from collections import Counter

from app.rag.chunker import CodeChunk

_WORD_RE = re.compile(r"[A-Za-z0-9]+")
_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")

STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "do",
    "does",
    "for",
    "from",
    "how",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "was",
    "were",
    "what",
    "where",
    "which",
    "with",
}


def tokenize(text: str) -> list[str]:
    """Turn text into lowercase search tokens.

    Splits snake_case and camelCase so code names match normal words.
    """
    text = _CAMEL_RE.sub(r"\1 \2", text)
    tokens = _WORD_RE.findall(text.lower())
    return [token for token in tokens if len(token) > 1 and token not in STOP_WORDS]


class BM25Retriever:
    """Simple in-memory BM25 lexical retriever for code chunks."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self._chunks: list[CodeChunk] = []
        self._term_freqs: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        self._doc_freq: Counter[str] = Counter()
        self._avg_doc_length = 0.0

    def add_chunks(self, chunks: list[CodeChunk]) -> None:
        """Add code chunks to the in-memory index."""
        for chunk in chunks:
            searchable_text = f"{chunk.path}\n{chunk.text}"
            tokens = tokenize(searchable_text)
            if not tokens:
                continue

            freqs = Counter(tokens)
            self._chunks.append(chunk)
            self._term_freqs.append(freqs)
            self._doc_lengths.append(len(tokens))

            for term in freqs:
                self._doc_freq[term] += 1

        total_tokens = sum(self._doc_lengths)
        self._avg_doc_length = (
            total_tokens / len(self._doc_lengths) if self._doc_lengths else 0.0
        )

    def search(self, query: str, k: int = 5) -> list[tuple[CodeChunk, float]]:
        """Return the top k chunks with BM25 scores."""
        if k <= 0 or not self._chunks or self._avg_doc_length == 0:
            return []

        query_tokens = tokenize(query)
        if not query_tokens:
            return []

        total_docs = len(self._chunks)
        results: list[tuple[CodeChunk, float]] = []

        for index, freqs in enumerate(self._term_freqs):
            doc_length = self._doc_lengths[index]
            score = 0.0

            for term in query_tokens:
                term_freq = freqs.get(term, 0)
                if term_freq == 0:
                    continue

                doc_freq = self._doc_freq.get(term, 0)
                idf = math.log(
                    1 + (total_docs - doc_freq + 0.5) / (doc_freq + 0.5)
                )
                norm = term_freq + self.k1 * (
                    1 - self.b + self.b * doc_length / self._avg_doc_length
                )
                score += idf * (term_freq * (self.k1 + 1)) / norm

            if score > 0:
                results.append((self._chunks[index], score))

        results.sort(key=lambda item: item[1], reverse=True)
        return results[:k]
