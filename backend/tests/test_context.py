import unittest

from app.rag.chunker import CodeChunk
from app.rag.context import build_context, build_prompt, chunks_to_sources


def make_chunk(path: str, text: str, start_line: int = 1, end_line: int = 2) -> CodeChunk:
    return CodeChunk(
        path=path,
        language="python",
        start_line=start_line,
        end_line=end_line,
        text=text,
    )


class ContextTest(unittest.TestCase):
    def test_build_context_has_labels_and_locations(self) -> None:
        chunks = [
            make_chunk("app/a.py", "def a(): pass", 1, 1),
            make_chunk("app/b.py", "def b(): pass", 5, 6),
        ]

        context = build_context(chunks)

        self.assertIn("[1] app/a.py:1-1", context)
        self.assertIn("def a(): pass", context)
        self.assertIn("[2] app/b.py:5-6", context)
        self.assertIn("def b(): pass", context)

    def test_empty_chunks_give_empty_context(self) -> None:
        self.assertEqual(build_context([]), "")

    def test_build_prompt_contains_rules_context_and_question(self) -> None:
        prompt = build_prompt("where is health?", "[1] app/a.py:1-1\npass")

        self.assertIn("Not enough information", prompt)
        self.assertIn("[1] app/a.py:1-1", prompt)
        self.assertIn("where is health?", prompt)

    def test_chunks_to_sources(self) -> None:
        chunks = [make_chunk("app/a.py", "x", 3, 9)]
        sources = chunks_to_sources(chunks)

        self.assertEqual(len(sources), 1)
        self.assertEqual(sources[0].path, "app/a.py")
        self.assertEqual(sources[0].start_line, 3)
        self.assertEqual(sources[0].end_line, 9)


if __name__ == "__main__":
    unittest.main()
