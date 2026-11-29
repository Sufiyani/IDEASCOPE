"""
IdeaScope – Quotas schemas (acceptance limits per category/SDG).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# ── Request Schemas ──────────────────────────────────────────────────────────


class QuotaCreate(BaseModel):
    """Create a new quota."""

    year: int = Field(..., ge=2020, le=2100)
    kind: str = Field(..., pattern=r"^(category|sdg)$")
    category_id: int | None = Field(None, ge=1)
    sdg_number: int | None = Field(None, ge=1, le=17)
    max_count: int = Field(default=15, ge=0)


class QuotaUpdate(BaseModel):
    """Update a quota."""

    max_count: int | None = Field(None, ge=0)


# ── Response Schemas ─────────────────────────────────────────────────────────


class QuotaResponse(BaseModel):
    """Quota response."""

    id: int
    year: int
    kind: str
    category_id: int | None
    sdg_number: int | None
    max_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
