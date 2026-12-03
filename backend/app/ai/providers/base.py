"""What every LLM provider must offer, and the usage record of each call.

The rest of the AI code never talks to Claude directly. It asks a provider for
a JSON answer that matches a Pydantic model. Two providers exist:
- ClaudeProvider: the real Claude API (costs money).
- MockProvider: fixed example answers (free, works offline).
"""

from __future__ import annotations

import json
import os
import threading
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# Price of Claude Opus 5.5 in dollars per token (input, output); used only for cost estimates.
PRICE_PER_TOKEN = {"claude-opus-5-5": (4 / 1_000_000, 20 / 1_000_000)}


class LLMError(RuntimeError):
    """The provider could not produce a valid answer (after its retries)."""


@dataclass
class LLMUsage:
    task: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    attempts: int = 1
    success: bool = True
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def cost(self) -> float:
        input_price, output_price = PRICE_PER_TOKEN.get(self.model, (0.0, 0.0))
        return self.input_tokens * input_price + self.output_tokens * output_price


_LOG_LOCK = threading.Lock()


def record_usage(usage: LLMUsage) -> None:
    """Append one usage row to a local log (the database copy is llm_usage)."""
    path = Path(
        os.getenv("LLM_USAGE_LOG", Path.home() / ".cache" / "ideascope" / "llm_usage.jsonl")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOG_LOCK, path.open("a", encoding="utf-8") as log:
        log.write(json.dumps({**asdict(usage), "cost": round(usage.cost, 6)}) + "\n")


class LLMProvider:
    name: str = "base"

    def complete_json(
        self,
        task: str,
        system: str,
        user: str,
        output_model: type[T],
        effort: str = "medium",
    ) -> tuple[T, LLMUsage]:
        """Return an instance of output_model filled by the LLM, plus the usage of the call."""
        raise NotImplementedError
