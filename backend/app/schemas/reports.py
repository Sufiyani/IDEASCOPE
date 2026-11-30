"""
IdeaScope – Readiness Report and suggestion schemas.
Owner: Member 1 (M Naqi Rahmani)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator


class SuggestionDecision(BaseModel):
    """The student's decision on one feature suggestion."""

    status: Literal["accepted", "rejected", "modified", "pending"]
    modified_text: str | None = None

    @model_validator(mode="after")
    def modified_needs_text(self) -> SuggestionDecision:
        if self.status == "modified" and not (self.modified_text or "").strip():
            raise ValueError("modified_text is required when status is 'modified'")
        return self
