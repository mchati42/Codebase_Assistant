import unittest

from app.rag.chunker import CodeChunk
from app.rag.retriever import BM25Retriever


def make_chunk(text: str, path: str = "app.py", start_line: int = 1) -> CodeChunk:
    end_line = start_line + max(len(text.splitlines()) - 1, 0)
    return CodeChunk(
        path=path,
        language="python",
        start_line=start_line,
        end_line=end_line,
        text=text,
    )


class BM25RetrieverTest(unittest.TestCase):
    def setUp(self) -> None:
        self.health = make_chunk(
            '@router.get("/health")\ndef health_check():\n    return {"status": "Ok"}',
            path="app/api/routes/health.py",
        )
        self.payment = make_chunk(
            "def pay_invoice(invoice_id):\n    return charge(invoice_id)\n",
            path="app/payments.py",
        )
        self.camel = make_chunk(
            "def getHealthStatus():\n    return True\n",
            path="app/status.py",
        )
        self.retriever = BM25Retriever()
        self.retriever.add_chunks([self.health, self.payment, self.camel])

    def test_finds_health_endpoint(self) -> None:
        results = self.retriever.search("where is the health endpoint?", k=5)

        self.assertGreaterEqual(len(results), 1)
        chunk, score = results[0]
        self.assertEqual(chunk.path, "app/api/routes/health.py")
        self.assertGreater(score, 0)

    def test_finds_payment_code(self) -> None:
        results = self.retriever.search("pay invoice", k=5)

        self.assertGreaterEqual(len(results), 1)
        self.assertEqual(results[0][0].path, "app/payments.py")

    def test_finds_snake_case_and_camel_case(self) -> None:
        invoice_results = self.retriever.search("invoice", k=5)
        self.assertEqual(invoice_results[0][0].path, "app/payments.py")

        status_results = self.retriever.search("health status", k=5)
        self.assertEqual(status_results[0][0].path, "app/status.py")

    def test_respects_k(self) -> None:
        results = self.retriever.search("health", k=1)
        self.assertEqual(len(results), 1)

    def test_no_match_returns_empty(self) -> None:
        results = self.retriever.search("quantum banana", k=5)
        self.assertEqual(results, [])

    def test_empty_retriever_returns_empty(self) -> None:
        retriever = BM25Retriever()
        self.assertEqual(retriever.search("health"), [])


if __name__ == "__main__":
    unittest.main()
