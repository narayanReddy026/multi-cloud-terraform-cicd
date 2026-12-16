"""Model backends.

Two modes, selected with ``MODEL_MODE``:

- ``mock`` (default): a deterministic stand-in that needs no GPU, no
  downloads, and no API keys. This is what CI, the test suite, and
  ``docker compose up`` use out of the box.
- ``huggingface``: loads a real causal LM via ``transformers``
  (install ``requirements-ml.txt``). Defaults to ``distilgpt2`` so it
  still runs on CPU; point ``MODEL_NAME`` at any Hub model.

Both backends share the same interface, so observability code never
cares which one is serving.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class GenerationResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_seconds: float


def _count_tokens(text: str) -> int:
    """Cheap whitespace token approximation for the mock backend."""
    return max(1, len(text.split()))


class MockModel:
    """Deterministic echo-style generator for local dev, CI, and demos."""

    name = "mock-llm"
    mode = "mock"

    def generate(self, prompt: str, max_new_tokens: int) -> GenerationResult:
        start = time.perf_counter()
        words = (
            f"[mock response] Processed prompt of {_count_tokens(prompt)} tokens. "
            "Set MODEL_MODE=huggingface to serve a real model."
        ).split()[:max_new_tokens]
        text = " ".join(words)
        return GenerationResult(
            text=text,
            prompt_tokens=_count_tokens(prompt),
            completion_tokens=_count_tokens(text),
            latency_seconds=time.perf_counter() - start,
        )


class HuggingFaceModel:
    """Real inference via transformers. Imported lazily so the base
    image stays small when running in mock mode."""

    mode = "huggingface"

    def __init__(self, model_name: str) -> None:
        from transformers import pipeline  # noqa: PLC0415 - intentional lazy import

        self.name = model_name
        self._pipeline = pipeline("text-generation", model=model_name)
        self._tokenizer = self._pipeline.tokenizer

    def generate(self, prompt: str, max_new_tokens: int) -> GenerationResult:
        start = time.perf_counter()
        output = self._pipeline(
            prompt,
            max_new_tokens=max_new_tokens,
            num_return_sequences=1,
            pad_token_id=self._tokenizer.eos_token_id,
        )[0]["generated_text"]
        completion = output[len(prompt) :].strip()
        return GenerationResult(
            text=completion,
            prompt_tokens=len(self._tokenizer(prompt)["input_ids"]),
            completion_tokens=len(self._tokenizer(completion)["input_ids"]),
            latency_seconds=time.perf_counter() - start,
        )


def load_model(mode: str, model_name: str) -> tuple[MockModel | HuggingFaceModel, float]:
    """Load the configured backend; returns (model, load_time_seconds)."""
    start = time.perf_counter()
    if mode == "huggingface":
        try:
            model: MockModel | HuggingFaceModel = HuggingFaceModel(model_name)
        except Exception:
            logger.exception(
                "Failed to load Hugging Face model %r; falling back to mock mode",
                model_name,
            )
            model = MockModel()
    else:
        model = MockModel()
    load_time = time.perf_counter() - start
    logger.info("Model ready: name=%s mode=%s load_time=%.3fs", model.name, model.mode, load_time)
    return model, load_time
