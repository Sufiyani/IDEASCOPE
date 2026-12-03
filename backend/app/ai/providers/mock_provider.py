"""Free, offline stand-in for Claude, used during development and in tests.

Every output model used with a provider defines a classmethod `example()` that
returns a realistic, valid answer. The mock simply returns that example, so
screens and endpoints can be built without spending API credits.
"""

from __future__ import annotations

from app.ai.providers.base import LLMError, LLMProvider, LLMUsage, T


class MockProvider(LLMProvider):
    name = "mock"

    def complete_json(
        self,
        task: str,
        system: str,
        user: str,
        output_model: type[T],
        effort: str = "medium",
    ) -> tuple[T, LLMUsage]:
        example = getattr(output_model, "example", None)
        if example is None:
            raise LLMError(f"{output_model.__name__} has no example() for the mock provider")
        return example(), LLMUsage(task=task, model="mock")
