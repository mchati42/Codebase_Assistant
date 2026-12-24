from typing import Protocol

DEFAULT_MODEL_NAME = "Qwen/Qwen3-0.6B"


class Generator(Protocol):
    def generate(self, prompt: str) -> str:
        ...


class QwenGenerator:
    """Local Qwen generator using Hugging Face transformers."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL_NAME,
        max_new_tokens: int = 256,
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
