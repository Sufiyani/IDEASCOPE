"""
IdeaScope – Settings schemas.
Owner: Member 3 (Sarmad Arshad)

Request/response shapes for system settings endpoints.
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ── Request schemas ───────────────────────────────────────────────────────────
class SettingUpsert(BaseModel):
    """Admin updates one setting."""

    value: str = Field(..., min_length=1)
    description: str | None = None


# ── Response schemas ──────────────────────────────────────────────────────────
class SettingResponse(BaseModel):
    """Single setting."""

    key: str
    value: str
    description: str | None
    updated_at: datetime

    model_config = {"from_attributes": True}


class SettingsListResponse(BaseModel):
    """All settings."""

    settings: list[SettingResponse]
