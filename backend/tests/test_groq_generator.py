import unittest
from unittest.mock import patch

from app.rag.generator import GeneratorError, GroqGenerator


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.is_success = 200 <= status_code < 300

    def json(self):
        return self._payload


class FakeClient:
    def __init__(self, response, calls):
        self._response = response
        self._calls = calls

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def post(self, url, headers=None, json=None):
        self._calls.append({"url": url, "headers": headers, "json": json})
        return self._response


class GroqGeneratorTest(unittest.TestCase):
    def test_calls_groq_endpoint_and_returns_answer(self) -> None:
        calls = []
        response = FakeResponse(
            payload={"choices": [{"message": {"content": "Short answer [1]."}}]}
        )
        generator = GroqGenerator(api_key="gsk-test", max_new_tokens=200)
        with patch("httpx.Client", return_value=FakeClient(response, calls)):
            answer = generator.generate("Question with context")

        self.assertEqual(answer, "Short answer [1].")
        call = calls[0]
        self.assertEqual(call["url"], "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(call["headers"]["Authorization"], "Bearer gsk-test")
        self.assertEqual(call["json"]["model"], "openai/gpt-oss-120b")
        self.assertEqual(call["json"]["max_tokens"], 200)

    def test_generic_openai_compatible_generator_uses_custom_url(self) -> None:
        from app.rag.generator import OpenAICompatibleGenerator

        calls = []
        response = FakeResponse(
            payload={"choices": [{"message": {"content": "Generic answer [1]."}}]}
        )
        generator = OpenAICompatibleGenerator(
            api_key="key-123",
            base_url="https://models.github.ai/inference/chat/completions",
            model_name="openai/gpt-4.1-mini",
            max_new_tokens=150,
        )
        with patch("httpx.Client", return_value=FakeClient(response, calls)):
            answer = generator.generate("Question")

        self.assertEqual(answer, "Generic answer [1].")
        self.assertEqual(
            calls[0]["url"],
            "https://models.github.ai/inference/chat/completions",
        )
        self.assertEqual(calls[0]["json"]["model"], "openai/gpt-4.1-mini")

    def test_missing_key_reports_not_configured(self) -> None:
        generator = GroqGenerator(api_key=None)
        with self.assertRaises(GeneratorError) as context:
            generator.generate("hello")
        self.assertTrue(context.exception.unavailable)
        self.assertIn("not configured", str(context.exception))

    def test_rate_limit_error_is_clear(self) -> None:
        calls = []
        response = FakeResponse(status_code=429, payload={})
        generator = GroqGenerator(api_key="gsk-test")
        with patch("httpx.Client", return_value=FakeClient(response, calls)):
            with self.assertRaises(GeneratorError) as context:
                generator.generate("hello")
        self.assertIn("rate limit", str(context.exception))


if __name__ == "__main__":
    unittest.main()
