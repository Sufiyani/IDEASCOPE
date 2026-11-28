"""
IdeaScope – Proposal schemas.
Owner: Member 3 (Sarmad Arshad)

Request/response shapes for student proposal endpoints.
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ── Request schemas ───────────────────────────────────────────────────────────
class ProposalCreate(BaseModel):
    """Student creates a new proposal."""

    title: str = Field(..., min_length=1, max_length=500)
    description: str = Field(..., min_length=1)
    objectives: list[str] = Field(default_factory=list)
    features: list[str] = Field(default_factory=list)
    # Document uploaded separately via multipart/form-data


class ProposalUpdate(BaseModel):
    """Student or admin updates proposal metadata."""

    title: str | None = Field(None, min_length=1, max_length=500)
    description: str | None = None
    objectives: list[str] | None = None
    features: list[str] | None = None


class FinalScopeCreate(BaseModel):
    """Student confirms final scope after reviewing readiness report."""

    final_title: str = Field(..., min_length=1, max_length=500)
    final_objectives: list[str] = Field(..., min_items=1)
    final_features: list[str] = Field(..., min_items=1)
    category_id: int = Field(..., ge=1, le=12)
    sdg_numbers: list[int] = Field(..., min_items=1)
    year: int = Field(..., ge=2000, le=2100)


# ── Response schemas ──────────────────────────────────────────────────────────
class DocumentResponse(BaseModel):
    """Uploaded document metadata."""

    id: int
    filename: str
    file_size: int
    mime_type: str
    uploaded_at: datetime
    extraction_error: str | None

    model_config = {"from_attributes": True}


class ProposalResponse(BaseModel):
    """Full proposal detail."""

    id: int
    group_id: int
    title: str
    description: str
    objectives: list[str]
    features: list[str]
    status: str
    documents: list[DocumentResponse] = []
    created_at: datetime
    updated_at: datetime
    analyzed_at: datetime | None

    model_config = {"from_attributes": True}


class ProposalListItem(BaseModel):
    """List view."""

    id: int
    group_id: int
    title: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ProposalListResponse(BaseModel):
    """Paginated list."""

    items: list[ProposalListItem]
    total: int
    page: int
    page_size: int


class FinalScopeResponse(BaseModel):
    """Confirmed final scope."""

    id: int
    proposal_id: int
    final_title: str
    final_objectives: list[str]
    final_features: list[str]
    category_id: int
    sdg_numbers: list[int]
    year: int
    confirmed_at: datetime

    model_config = {"from_attributes": True}
