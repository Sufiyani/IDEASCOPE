"""
IdeaScope – Settings schemas (system configuration).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

# ── Request Schemas ──────────────────────────────────────────────────────────


class SettingUpdate(BaseModel):
    """Update a setting value."""

    value: Any
    description: str | None = None


# ── Response Schemas ─────────────────────────────────────────────────────────


class SettingResponse(BaseModel):
    """Setting response."""

    id: int
    key: str
    value: Any
    description: str | None
    updated_by: int | None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
