"""
IdeaScope – Abstracts schemas (past FYP projects).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

# ── Request Schemas ──────────────────────────────────────────────────────────


class PastProjectCreate(BaseModel):
    """Create a new past project."""

    title: str = Field(..., min_length=1, max_length=500)
    abstract: str = Field(..., min_length=10)
    batch: str = Field(..., pattern=r"^\d{4}[FS]$")  # e.g. "2022F", "2023S"
    supervisor: str | None = None
    primary_category_id: int | None = None
    secondary_category_id: int | None = None
    project_type: str | None = Field(None, pattern=r"^(research|product_service|both|unclear)$")
    sdg_raw: str | None = None


class PastProjectUpdate(BaseModel):
    """Update a past project."""

    title: str | None = Field(None, min_length=1, max_length=500)
    abstract: str | None = Field(None, min_length=10)
    batch: str | None = Field(None, pattern=r"^\d{4}[FS]$")
    supervisor: str | None = None
    primary_category_id: int | None = None
    secondary_category_id: int | None = None
    project_type: str | None = Field(None, pattern=r"^(research|product_service|both|unclear)$")
    status: str | None = Field(
        None, pattern=r"^(pending|processing|completed|review_required|failed)$"
    )
    needs_review: bool | None = None
    review_notes: str | None = None


# ── Response Schemas ─────────────────────────────────────────────────────────


class PastProjectResponse(BaseModel):
    """Past project response."""

    id: int
    ref_code: str | None
    batch: str
    title: str
    project_type: str | None
    abstract: str
    abstract_words: int
    content_hash: str
    supervisor: str | None
    primary_category_id: int | None
    secondary_category_id: int | None
    status: str
    needs_review: bool
    review_notes: str | None
    duplicate_of_id: int | None
    hidden: bool = False
    # AI extraction (empty until processed): problem, objectives, features, category, SDGs
    problem: str | None = None
    extracted: dict | None = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class BatchSummary(BaseModel):
    """One batch of past projects with its processing state (admin past-projects page)."""

    batch: str
    total: int
    completed: int
    in_progress: int
    failed: int
    needs_review: int
    hidden: int


class BatchVisibility(BaseModel):
    hidden: bool


class ImportBatchResponse(BaseModel):
    """Import batch response."""

    id: int
    file_name: str
    batch: str | None
    total_rows: int
    created_count: int
    duplicate_count: int
    failed_count: int
    status: str
    uploaded_by: int | None
    created_at: datetime

    class Config:
        from_attributes = True
