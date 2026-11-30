"""The real Claude API.

The API key comes from the ANTHROPIC_API_KEY environment variable (the SDK reads
it itself) and the model from CLAUDE_MODEL (default claude-opus-5-5). Answers
are forced into the requested JSON schema with structured outputs, then checked
with Pydantic; an invalid or cut-off answer is asked for again, up to three times.

Server-side refusal fallback is on: if a safety check declines a request, the
API re-runs it on a fallback model in the same call instead of failing.
"""

from __future__ import annotations

import os

import anthropic
from pydantic import ValidationError

from app.ai.providers.base import LLMError, LLMProvider, LLMUsage, T, record_usage
from app.ai.validation import strict_schema

DEFAULT_MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeProvider(LLMProvider):
    name = "claude"

    def __init__(self, model: str | None = None, max_attempts: int = 3):
        self.model = model or os.getenv("CLAUDE_MODEL", DEFAULT_MODEL)
        self.max_attempts = max_attempts
        self.client = anthropic.Anthropic()

    def complete_json(
        self,
        task: str,
        system: str,
        user: str,
        output_model: type[T],
        effort: str = "medium",
    ) -> tuple[T, LLMUsage]:
        schema = strict_schema(output_model)
        usage = LLMUsage(task=task, model=self.model, attempts=0)
        problem = "no attempt made"

        for attempt in range(1, self.max_attempts + 1):
            usage.attempts = attempt
            try:
                response = self.client.beta.messages.create(
                    model=self.model,
                    max_tokens=16000,
                    system=system,
                    messages=[{"role": "user", "content": user}],
                    output_config={
                        "effort": effort,
                        "format": {"type": "json_schema", "schema": schema},
                    },
                    betas=[FALLBACK_BETA],
                    fallbacks="default",
                )
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as error:
                raise LLMError(f"Claude API key problem: {error.message}") from error
            except anthropic.BadRequestError as error:
                raise LLMError(f"Claude rejected the request: {error.message}") from error

            usage.model = response.model
            usage.input_tokens += response.usage.input_tokens
            usage.output_tokens += response.usage.output_tokens

            if response.stop_reason == "refusal":
                problem = "Claude declined the request"
                break
            if response.stop_reason == "max_tokens":
                problem = "answer was cut off (max_tokens)"
                continue

            text = next((block.text for block in response.content if block.type == "text"), "")
            try:
                result = output_model.model_validate_json(text)
            except ValidationError as error:
                problem = f"answer did not match the schema: {error.errors()[:1]}"
                continue

            record_usage(usage)
            return result, usage

        usage.success = False
        record_usage(usage)
        raise LLMError(f"{task}: {problem} (after {usage.attempts} attempt(s))")
