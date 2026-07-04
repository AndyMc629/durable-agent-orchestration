"""Environment-driven configuration for the demo scaffold.

All knobs live here; nothing else reads the environment directly. The one
provider switch (``PROVIDER``) is consumed exclusively by
:func:`src.common.model.build_model`.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["anthropic", "gemini"]


class Settings(BaseSettings):
    """Process-wide settings, loaded from the environment and ``.env``."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    provider: Provider = "anthropic"
    # LiteLLM route string: swapping provider is a one-line change here,
    # e.g. "openai/gpt-4o-mini" (plus the matching key below).
    anthropic_model: str = "anthropic/claude-haiku-4-5"
    # ADK-registry Gemini string, as used in the official integration docs.
    gemini_model: str = "gemini-flash-latest"

    anthropic_api_key: str | None = None
    gemini_api_key: str | None = None

    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"
    task_queue: str = "adk-demos"

    @property
    def model_name(self) -> str:
        return self.anthropic_model if self.provider == "anthropic" else self.gemini_model

    def export_provider_key(self) -> None:
        """Fail fast if the active provider's key is missing; export it for the SDKs.

        LiteLLM and google-genai read keys from ``os.environ``, not from our
        settings object, so a key loaded from ``.env`` must be re-exported.
        """
        if self.provider == "anthropic":
            if not self.anthropic_api_key:
                raise RuntimeError(
                    "PROVIDER=anthropic but ANTHROPIC_API_KEY is not set "
                    "(export it or add it to .env)."
                )
            os.environ.setdefault("ANTHROPIC_API_KEY", self.anthropic_api_key)
        else:
            if not self.gemini_api_key:
                raise RuntimeError(
                    "PROVIDER=gemini but GEMINI_API_KEY is not set (export it or add it to .env)."
                )
            os.environ.setdefault("GEMINI_API_KEY", self.gemini_api_key)
            os.environ.setdefault("GOOGLE_API_KEY", self.gemini_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
