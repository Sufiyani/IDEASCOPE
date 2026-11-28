"""
IdeaScope – Quota schemas.
Owner: Member 3 (Sarmad Arshad)

Request/response shapes for quota management endpoints.
"""

from pydantic import BaseModel, Field


# ── Request schemas ───────────────────────────────────────────────────────────
class QuotaUpsert(BaseModel):
    """Admin sets quota for a category in a specific year."""

    category_id: int = Field(..., ge=1, le=12)
    max_projects: int = Field(..., ge=0)


# ── Response schemas ──────────────────────────────────────────────────────────
class QuotaResponse(BaseModel):
    """Single quota detail."""

    year: int
    category_id: int
    max_projects: int
    used: int
    available: int  # computed: max_projects - used

    model_config = {"from_attributes": True}


class QuotaListResponse(BaseModel):
    """List of quotas for a year."""

    year: int
    quotas: list[QuotaResponse]


class QuotaStatusResponse(BaseModel):
    """Quota availability status (student read-only)."""

    year: int
    category_id: int
    category_name: str
    max_projects: int
    used: int
    available: int
    is_full: bool

    model_config = {"from_attributes": True}
