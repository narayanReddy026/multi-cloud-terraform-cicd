"""Runtime configuration, sourced entirely from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "llm-observability-stack")
    environment: str = os.getenv("ENVIRONMENT", "local")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))

    # "mock" runs anywhere with no downloads; "huggingface" loads a real model.
    model_mode: str = os.getenv("MODEL_MODE", "mock").lower()
    model_name: str = os.getenv("MODEL_NAME", "distilgpt2")
    max_new_tokens: int = int(os.getenv("MAX_NEW_TOKENS", "128"))


settings = Settings()
