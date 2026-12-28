from typing import Protocol

DEFAULT_MODEL_NAME = "@cf/qwen/qwen2.5-coder-32b-instruct"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


class GeneratorError(Exception):
    """Raised when the configured answer generator cannot produce a response."""

    def __init__(self, message: str, *, unavailable: bool = False) -> None:
        super().__init__(message)
        self.unavailable = unavailable


class Generator(Protocol):
    def generate(self, prompt: str) -> str:
        ...


class WorkersAIGenerator:
    """Cloudflare Workers AI text generator called through the REST API."""

    def __init__(
        self,
        account_id: str | None,
        api_token: str | None,
        model_name: str = DEFAULT_MODEL_NAME,
        max_new_tokens: int = 700,
        timeout_seconds: float = 60.0,
    ) -> None:
        self._account_id = account_id
        self._api_token = api_token
        self._model_name = model_name
        self._max_new_tokens = max_new_tokens
        self._timeout_seconds = timeout_seconds

    def generate(self, prompt: str) -> str:
        if not self._account_id or not self._api_token:
            raise GeneratorError(
                "Cloudflare Workers AI is not configured on the backend.",
                unavailable=True,
            )

        import httpx

        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{self._account_id}/ai/run/{self._model_name}"
        )
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a careful codebase assistant. Explain the "
                        "relevant code clearly and use only the provided context."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "max_tokens": self._max_new_tokens,
            "temperature": 0.1,
        }
        headers = {
            "Authorization": f"Bearer {self._api_token}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self._timeout_seconds) as client:
                response = client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise GeneratorError(
                "The AI service took too long to respond. Please try again.",
                unavailable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise GeneratorError(
                "The AI service could not be reached. Please try again later.",
                unavailable=True,
            ) from exc

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.status_code in {400, 403}:
            detail = _extract_error(data) or "The AI request was rejected."
            # Workers AI quota / billing failures commonly show up as 400/403.
            raise GeneratorError(
                f"The AI service is unavailable or the free quota is exhausted: {detail}",
                unavailable=True,
            )
        if response.status_code == 429:
            raise GeneratorError(
                "The AI service rate limit was reached. Please try again shortly.",
                unavailable=True,
            )
        if response.status_code >= 500:
            raise GeneratorError(
                "The AI service is temporarily unavailable. Please try again later.",
                unavailable=True,
            )
        if not response.is_success:
            detail = _extract_error(data) or f"HTTP {response.status_code}"
            raise GeneratorError(f"AI generation failed: {detail}")

        result = data.get("result", data)
        text = ""
        if isinstance(result, dict):
            text = result.get("response") or ""
            if not text and isinstance(result.get("choices"), list):
                choice = result["choices"][0] if result["choices"] else {}
                message = choice.get("message", {}) if isinstance(choice, dict) else {}
                text = message.get("content") or ""
        elif isinstance(result, str):
            text = result

        text = str(text).strip()
        if not text:
            raise GeneratorError("The AI service returned an empty response.")
        return text


def _extract_error(data: dict) -> str | None:
    if isinstance(data, dict):
        error = data.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
        if isinstance(error, str) and error:
            return error
    errors = data.get("errors") if isinstance(data, dict) else None
    if isinstance(errors, list) and errors:
        first = errors[0]
        if isinstance(first, dict):
            return str(first.get("message") or first.get("code") or "")
        return str(first)
    if isinstance(data, dict):
        detail = data.get("detail")
        if detail:
            return str(detail)
    return None


class OpenAICompatibleGenerator:
    """Generator for OpenAI-compatible chat-completions APIs."""

    def __init__(
        self,
        api_key: str | None,
        base_url: str,
        model_name: str,
        max_new_tokens: int = 300,
        timeout_seconds: float = 60.0,
        service_name: str = "AI service",
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url
        self._model_name = model_name
        self._max_new_tokens = max_new_tokens
        self._timeout_seconds = timeout_seconds
        self._service_name = service_name

    def generate(self, prompt: str) -> str:
        if not self._api_key:
            raise GeneratorError(
                f"{self._service_name} is not configured on the backend. "
                "Set the API key in backend/.env.",
                unavailable=True,
            )

        import httpx

        payload = {
            "model": self._model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a precise codebase assistant. Answer using only "
                        "the provided context and be concise."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "max_tokens": self._max_new_tokens,
            "temperature": 0.1,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self._timeout_seconds) as client:
                response = client.post(self._base_url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise GeneratorError(
                "The AI service took too long to respond. Please try again.",
                unavailable=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise GeneratorError(
                "The AI service could not be reached. Please try again later.",
                unavailable=True,
            ) from exc

        try:
            data = response.json()
        except ValueError:
            data = {}

        if response.status_code in {400, 401, 403}:
            detail = _extract_error(data) or "The AI request was rejected."
            raise GeneratorError(
                f"The AI service is unavailable or the API key/quota is invalid: {detail}",
                unavailable=True,
            )
        if response.status_code == 429:
            raise GeneratorError(
                "The AI service rate limit was reached. Please try again shortly.",
                unavailable=True,
            )
        if response.status_code >= 500:
            raise GeneratorError(
                "The AI service is temporarily unavailable. Please try again later.",
                unavailable=True,
            )
        if not response.is_success:
            detail = _extract_error(data) or f"HTTP {response.status_code}"
            raise GeneratorError(f"AI generation failed: {detail}")

        text = ""
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            choice = choices[0] if isinstance(choices[0], dict) else {}
            message = choice.get("message", {}) if isinstance(choice, dict) else {}
            text = message.get("content") or ""

        text = str(text).strip()
        if not text:
            raise GeneratorError("The AI service returned an empty response.")
        return text


class GroqGenerator(OpenAICompatibleGenerator):
    """Fast hosted generator using Groq's OpenAI-compatible chat API."""

    def __init__(
        self,
        api_key: str | None,
        model_name: str = DEFAULT_GROQ_MODEL,
        max_new_tokens: int = 300,
        timeout_seconds: float = 60.0,
    ) -> None:
        super().__init__(
            api_key=api_key,
            base_url=GROQ_API_URL,
            model_name=model_name,
            max_new_tokens=max_new_tokens,
            timeout_seconds=timeout_seconds,
            service_name="Groq",
        )


class QwenGenerator:
    """Optional local Qwen generator using Hugging Face transformers."""

    def __init__(
        self,
        model_name: str = "Qwen/Qwen3-0.6B",
        max_new_tokens: int = 512,
    ) -> None:
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(model_name)
        self._model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype="auto",
            device_map="auto",
        )
        self._max_new_tokens = max_new_tokens

    def generate(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        chat_text = self._tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        model_inputs = self._tokenizer(
            [chat_text],
            return_tensors="pt",
        ).to(self._model.device)
        output_ids = self._model.generate(
            **model_inputs,
            max_new_tokens=self._max_new_tokens,
            do_sample=False,
        )
        new_ids = output_ids[0][model_inputs.input_ids.shape[1]:]
        return self._tokenizer.decode(
            new_ids,
            skip_special_tokens=True,
        ).strip()
