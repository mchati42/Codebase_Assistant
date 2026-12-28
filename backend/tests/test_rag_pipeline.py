import unittest

import numpy as np

from app.rag.chunker import CodeChunk
from app.rag.embeddings import HashingEmbedder, cosine_similarity
from app.rag.evaluation import evaluate_search_function
from app.rag.hybrid import HybridRetriever, reciprocal_rank_fusion
from app.rag.vector_store import InMemoryVectorStore, QdrantVectorStore


def make_chunk(path: str, text: str, start_line: int = 1) -> CodeChunk:
    end_line = start_line + max(len(text.splitlines()) - 1, 0)
    return CodeChunk(
        path=path,
        language="python",
        start_line=start_line,
        end_line=end_line,
        text=text,
    )


class EmbeddingsTest(unittest.TestCase):
    def test_hashing_embedder_is_deterministic_and_normalized(self) -> None:
        embedder = HashingEmbedder(dimension=32)
        first = embedder.embed(["get_user_id"])[0]
        second = embedder.embed(["get_user_id"])[0]

        self.assertEqual(first, second)
        self.assertAlmostEqual(float(np.linalg.norm(first)), 1.0, places=5)

    def test_cosine_similarity(self) -> None:
        scores = cosine_similarity([1, 0], [[1, 0], [0, 1], [0, 0]])
        self.assertAlmostEqual(float(scores[0]), 1.0)
        self.assertAlmostEqual(float(scores[1]), 0.0)
        self.assertAlmostEqual(float(scores[2]), 0.0)


class VectorStoreTest(unittest.TestCase):
    def test_in_memory_store_search_and_delete(self) -> None:
        store = InMemoryVectorStore()
        embedder = HashingEmbedder(dimension=32)
        chunks = [
            make_chunk("health.py", '@router.get("/health")'),
            make_chunk("payments.py", "def pay_invoice(invoice_id): pass"),
        ]
        store.upsert(1, chunks, embedder.embed([c.text for c in chunks]))

        results = store.search(1, embedder.embed(["health endpoint"])[0], k=1)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0].path, "health.py")

        store.delete_repository(1)
        self.assertEqual(store.search(1, [1.0] * 32), [])

    def test_qdrant_store_local_memory_mode(self) -> None:
        from qdrant_client import QdrantClient

        client = QdrantClient(":memory:")
        store = QdrantVectorStore(
            url=None,
            collection_name="test_chunks",
            dimension=32,
            client=client,
        )
        embedder = HashingEmbedder(dimension=32)
        chunks = [
            make_chunk("health.py", '@router.get("/health")'),
            make_chunk("payments.py", "def pay_invoice(invoice_id): pass"),
        ]
        store.upsert(1, chunks, embedder.embed([c.text for c in chunks]))
        store.upsert(
            2,
            [make_chunk("other.py", "health other repo")],
            embedder.embed(["health other repo"]),
        )

        results = store.search(1, embedder.embed(["health endpoint"])[0], k=2)
        self.assertGreaterEqual(len(results), 1)
        self.assertTrue(all(chunk.path != "other.py" for chunk, _ in results))

        store.delete_repository(1)
        self.assertEqual(
            store.search(1, embedder.embed(["health"])[0], k=5),
            [],
        )


class HybridRetrieverTest(unittest.TestCase):
    def setUp(self) -> None:
        self.embedder = HashingEmbedder(dimension=64)
        self.chunks = [
            make_chunk("app/health.py", '@router.get("/health")\ndef health_check(): pass'),
            make_chunk("app/payments.py", "def pay_invoice(invoice_id): return charge(invoice_id)"),
            make_chunk("app/auth.py", "def login_user(username, password): pass"),
        ]
        self.store = InMemoryVectorStore()
        self.store.upsert(
            1,
            self.chunks,
            self.embedder.embed([f"{c.path}\n{c.text}" for c in self.chunks]),
        )
        self.retriever = HybridRetriever(
            chunks=self.chunks,
            embedder=self.embedder,
            vector_store=self.store,
            repository_id=1,
        )

    def test_hybrid_retrieval_finds_health_and_payments(self) -> None:
        health = self.retriever.search("where is the health endpoint?", k=2)
        self.assertEqual(health[0][0].path, "app/health.py")

        payment = self.retriever.search("pay invoice", k=2)
        self.assertEqual(payment[0][0].path, "app/payments.py")

    def test_rrf_fusion_deduplicates_chunks(self) -> None:
        chunk = self.chunks[0]
        fused = reciprocal_rank_fusion([[(chunk, 1.0)], [(chunk, 1.0)]])
        self.assertEqual(len(fused), 1)
        self.assertAlmostEqual(fused[0][1], 2 / 61)


class EvaluationTest(unittest.TestCase):
    def test_recall_and_mrr(self) -> None:
        chunks = [
            make_chunk("a.py", "health"),
            make_chunk("b.py", "payments"),
        ]
        embedder = HashingEmbedder(dimension=16)
        store = InMemoryVectorStore()
        store.upsert(1, chunks, embedder.embed([c.text for c in chunks]))
        hybrid = HybridRetriever(chunks, embedder, store, 1)

        metrics = evaluate_search_function(
            "hybrid",
            lambda q, k: hybrid.search(q, k),
            [{"question": "health", "expected_paths": ["a.py"]}],
            k=2,
        )
        self.assertEqual(metrics.recall_at_k, 1.0)
        self.assertAlmostEqual(metrics.mrr, 1.0)


if __name__ == "__main__":
    unittest.main()
