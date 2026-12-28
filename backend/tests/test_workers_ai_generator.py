import unittest
from unittest.mock import patch

from app.rag.generator import GeneratorError, WorkersAIGenerator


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


class WorkersAIGeneratorTest(unittest.TestCase):
    def test_calls_cloudflare_rest_endpoint_and_returns_response(self) -> None:
        calls = []
        response = FakeResponse(payload={"result": {"response": "A useful answer [1]."}})
        generator = WorkersAIGenerator(
            account_id="account-123",
            api_token="secret-token",
            model_name="@cf/qwen/qwen2.5-coder-32b-instruct",
            max_new_tokens=700,
            timeout_seconds=12,
        )
        with patch("httpx.Client", return_value=FakeClient(response, calls)):
            answer = generator.generate("Question with context")

        self.assertEqual(answer, "A useful answer [1].")
        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertEqual(
            call["url"],
            "https://api.cloudflare.com/client/v4/accounts/account-123/ai/run/"
            "@cf/qwen/qwen2.5-coder-32b-instruct",
        )
        self.assertEqual(call["headers"]["Authorization"], "Bearer secret-token")
        self.assertEqual(call["json"]["max_tokens"], 700)
        self.assertEqual(call["json"]["temperature"], 0.1)
        self.assertEqual(call["json"]["messages"][1]["content"], "Question with context")

    def test_missing_credentials_is_reported_as_unavailable(self) -> None:
        generator = WorkersAIGenerator(account_id=None, api_token=None)
        with self.assertRaises(GeneratorError) as context:
            generator.generate("hello")
        self.assertTrue(context.exception.unavailable)
        self.assertIn("not configured", str(context.exception))

    def test_rate_limit_and_quota_errors_are_clear(self) -> None:
        calls = []
        generator = WorkersAIGenerator(account_id="a", api_token="t")

        limited = FakeResponse(status_code=429, payload={"errors": [{"message": "rate limited"}]})
        with patch("httpx.Client", return_value=FakeClient(limited, calls)):
            with self.assertRaises(GeneratorError) as context:
                generator.generate("hello")
        self.assertIn("rate limit", str(context.exception))

        quota = FakeResponse(
            status_code=400,
            payload={"errors": [{"message": "daily free allocation exhausted"}]},
        )
        with patch("httpx.Client", return_value=FakeClient(quota, calls)):
            with self.assertRaises(GeneratorError) as context:
                generator.generate("hello")
        self.assertIn("quota", str(context.exception))
        self.assertTrue(context.exception.unavailable)


if __name__ == "__main__":
    unittest.main()
