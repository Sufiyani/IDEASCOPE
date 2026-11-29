"""
IdeaScope – Proposals schemas.
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

# ── Request Schemas ──────────────────────────────────────────────────────────


class ProposalCreate(BaseModel):
    """Create a new proposal."""

    group_id: int
    year: int = Field(..., ge=2020, le=2030)
    title: str = Field(..., min_length=1, max_length=500)
    project_type: str | None = Field(None, pattern=r"^(research|product_service)$")
    form_data: dict[str, Any]
    idea_text: str | None = None


class ProposalUpdate(BaseModel):
    """Update a proposal."""

    title: str | None = Field(None, min_length=1, max_length=500)
    project_type: str | None = Field(None, pattern=r"^(research|product_service)$")
    form_data: dict[str, Any] | None = None
    idea_text: str | None = None
    status: str | None = None


class DocumentUpload(BaseModel):
    """Document upload metadata."""

    doc_type: str = Field(..., pattern=r"^(abstract|supplementary|other)$")


class FinalScopeCreate(BaseModel):
    """Create final scope for a proposal."""

    primary_category_id: int
    secondary_category_id: int | None = None
    sdg_numbers: list[int] = Field(..., min_items=1, max_items=17)
    features: dict[str, Any] = Field(default_factory=dict)


# ── Response Schemas ─────────────────────────────────────────────────────────


class ProposalResponse(BaseModel):
    """Proposal response."""

    id: int
    group_id: int
    year: int
    title: str
    project_type: str | None
    form_data: dict[str, Any]
    idea_document_id: int | None
    idea_text: str | None
    status: str
    submitted_at: datetime | None
    created_by: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    """Document response."""

    id: int
    proposal_id: int
    file_name: str
    file_path: str
    file_size: int
    mime_type: str
    doc_type: str
    uploaded_by: int
    created_at: datetime

    class Config:
        from_attributes = True


class FinalScopeResponse(BaseModel):
    """Final scope response."""

    id: int
    proposal_id: int
    primary_category_id: int
    secondary_category_id: int | None
    features: dict[str, Any]
    confirmed_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
