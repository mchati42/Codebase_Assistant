import hashlib
import math
import re
from typing import Protocol

import numpy as np

_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


class Embedder(Protocol):
    dimension: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


def _tokenize(text: str) -> list[str]:
    text = _CAMEL_RE.sub(r"\1 \2", text)
    text = text.replace("_", " ")
    return [token.lower() for token in _TOKEN_RE.findall(text)]


class HashingEmbedder:
    """Deterministic offline bag-of-tokens hashing embedder.

    Useful for development and tests without downloading a model. It produces
    unit-length vectors so cosine similarity is a plain dot product.
    """

    def __init__(self, dimension: int = 384) -> None:
        if dimension <= 0:
            raise ValueError("Embedding dimension must be positive")
        self.dimension = dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []

        for text in texts:
            vector = np.zeros(self.dimension, dtype=np.float64)
            counts: dict[str, int] = {}
            for token in _tokenize(text):
                counts[token] = counts.get(token, 0) + 1

            for token, count in counts.items():
                digest = hashlib.blake2b(
                    token.encode("utf-8"),
                    digest_size=8,
                ).digest()
                value = int.from_bytes(digest, "big")
                index = value % self.dimension
                sign = 1.0 if ((value >> 8) & 1) == 0 else -1.0
                weight = 1.0 + math.log(count)
                vector[index] += sign * weight

            norm = float(np.linalg.norm(vector))
            if norm > 0:
                vector /= norm

            vectors.append(vector.tolist())

        return vectors


class TransformerEmbedder:
    """Embedding model backed by Hugging Face transformers (lazy loaded)."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        dimension: int | None = None,
    ) -> None:
        from transformers import AutoModel, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModel.from_pretrained(model_name)
        self._model.eval()
        self.dimension = int(dimension or self._model.config.hidden_size)

    def embed(self, texts: list[str]) -> list[list[float]]:
        import torch

        inputs = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors="pt",
        )
        with torch.no_grad():
            outputs = self._model(**inputs)

        mask = inputs["attention_mask"].unsqueeze(-1).float()
        pooled = (outputs.last_hidden_state * mask).sum(dim=1) / mask.sum(
            dim=1
        ).clamp(min=1e-9)
        normalized = torch.nn.functional.normalize(pooled, p=2, dim=1)
        return normalized.tolist()


def build_embedder(
    provider: str = "hashing",
    dimension: int = 384,
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
) -> Embedder:
    provider_name = provider.lower()
    if provider_name in {"hashing", "hash"}:
        return HashingEmbedder(dimension=dimension)
    if provider_name in {"transformers", "sentence_transformers", "huggingface"}:
        return TransformerEmbedder(model_name=model_name, dimension=dimension)
    raise ValueError(f"Unknown embedding provider: {provider}")


def cosine_similarity(
    query_vector: list[float] | np.ndarray,
    vectors: list[list[float]] | np.ndarray,
) -> np.ndarray:
    query = np.asarray(query_vector, dtype=np.float64)
    matrix = np.asarray(vectors, dtype=np.float64)
    if matrix.ndim == 1:
        matrix = matrix.reshape(1, -1)

    query_norm = np.linalg.norm(query)
    row_norms = np.linalg.norm(matrix, axis=1)
    denominators = query_norm * row_norms
    denominators[denominators == 0] = 1.0
    return (matrix @ query) / denominators
