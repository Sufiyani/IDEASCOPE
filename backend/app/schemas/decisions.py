"""IdeaScope – committee decision schemas (Member 1, planned for Member 2)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

DecisionValue = Literal["accepted", "accepted_with_modifications", "major_revision", "disapproved"]


class DecisionCreate(BaseModel):
    decision: DecisionValue
    comments: str = Field("", max_length=5000)
    conditions: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("comments")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()

    @field_validator("conditions")
    @classmethod
    def _conditions(cls, value: list[str]) -> list[str]:
        cleaned = [c.strip() for c in value if c.strip()]
        if any(len(c) > 500 for c in cleaned):
            raise ValueError("a condition can have at most 500 characters")
        return cleaned

    @model_validator(mode="after")
    def _comments_when_not_accepted(self) -> DecisionCreate:
        # the group must learn why: every decision except a plain accept needs comments
        if self.decision != "accepted" and not self.comments:
            raise ValueError("comments are required for this decision")
        if self.decision == "accepted_with_modifications" and not (
            self.conditions or self.comments
        ):
            raise ValueError("list the modifications")
        return self


class DecisionCorrect(DecisionCreate):
    reason: str = Field(..., min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _reason(cls, value: str) -> str:
        return value.strip()


class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    proposal_id: int
    decision: str
    comments: str | None
    conditions: list[str]
    version_reviewed: int | None
    is_current: bool
    corrects_id: int | None
    reason: str | None
    decided_by: int
    created_at: datetime


class StudentDecisionOut(BaseModel):
    """What the group sees: the decision, never who of the admins recorded it."""

    model_config = ConfigDict(from_attributes=True)

    decision: str
    comments: str | None
    conditions: list[str]
    version_reviewed: int | None
    created_at: datetime
