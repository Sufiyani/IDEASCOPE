"""Pick the LLM provider from the LLM_PROVIDER environment variable: "mock" (default) or "claude"."""

from __future__ import annotations

import os
from functools import lru_cache

from app.ai.providers.base import LLMProvider


@lru_cache(maxsize=1)
def get_provider() -> LLMProvider:
    choice = os.getenv("LLM_PROVIDER", "mock").lower()
    if choice == "claude":
        from app.ai.providers.claude_provider import ClaudeProvider

        return ClaudeProvider()
    if choice == "mock":
        from app.ai.providers.mock_provider import MockProvider

        return MockProvider()
    raise ValueError(f"Unknown LLM_PROVIDER '{choice}'; use 'mock' or 'claude'")
