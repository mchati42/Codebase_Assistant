import unittest

from app.rag.chunker import CodeChunk
from app.rag.context import build_context, build_prompt
from app.rag.generator import Generator


class FakeGenerator:
    def generate(self, prompt: str) -> str:
        assert "Context:" in prompt
        assert "Question:" in prompt
        return "The health endpoint is in app.py [1]."


class GeneratorTest(unittest.TestCase):
    def test_fake_generator_implements_protocol(self) -> None:
        chunk = CodeChunk(
            path="app.py",
            language="python",
            start_line=1,
            end_line=2,
            text='@router.get("/health")',
        )
        prompt = build_prompt(
            "where is the health endpoint?",
            build_context([chunk]),
        )

        generator: Generator = FakeGenerator()
        answer = generator.generate(prompt)

        self.assertIn("health endpoint", answer)
        self.assertIn("[1]", answer)


if __name__ == "__main__":
    unittest.main()
