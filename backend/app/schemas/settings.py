"""
IdeaScope – Settings schemas (system configuration).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ── Request Schemas ──────────────────────────────────────────────────────────


class SettingUpdate(BaseModel):
    """Update a setting value."""

    value: Any
    description: Optional[str] = None


# ── Response Schemas ─────────────────────────────────────────────────────────


class SettingResponse(BaseModel):
    """Setting response."""

    id: int
    key: str
    value: Any
    description: Optional[str]
    updated_by: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
