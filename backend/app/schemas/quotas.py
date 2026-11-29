"""
IdeaScope – Quotas schemas (AI usage tracking).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Request Schemas ──────────────────────────────────────────────────────────


class QuotaCreate(BaseModel):
    """Create a new quota."""

    entity_type: str = Field(..., pattern=r"^(user|group|global)$")
    entity_id: Optional[int] = None
    period: str = Field(..., pattern=r"^(daily|weekly|monthly)$")
    limit_requests: int = Field(..., ge=0)
    limit_tokens: int = Field(..., ge=0)
    period_start: datetime
    period_end: datetime


class QuotaUpdate(BaseModel):
    """Update a quota."""

    limit_requests: Optional[int] = Field(None, ge=0)
    limit_tokens: Optional[int] = Field(None, ge=0)
    used_requests: Optional[int] = Field(None, ge=0)
    used_tokens: Optional[int] = Field(None, ge=0)


# ── Response Schemas ─────────────────────────────────────────────────────────


class QuotaResponse(BaseModel):
    """Quota response."""

    id: int
    entity_type: str
    entity_id: Optional[int]
    period: str
    limit_requests: int
    used_requests: int
    limit_tokens: int
    used_tokens: int
    period_start: datetime
    period_end: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
