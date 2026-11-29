"""
IdeaScope – Abstracts schemas (past FYP projects).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Request Schemas ──────────────────────────────────────────────────────────


class PastProjectCreate(BaseModel):
    """Create a new past project."""

    title: str = Field(..., min_length=1, max_length=500)
    abstract: str = Field(..., min_length=10)
    batch: str = Field(..., pattern=r"^\d{4}[FS]$")  # e.g. "2022F", "2023S"
    supervisor: Optional[str] = None
    primary_category_id: Optional[int] = None
    secondary_category_id: Optional[int] = None
    project_type: Optional[str] = Field(
        None, pattern=r"^(research|product_service|both|unclear)$"
    )
    sdg_raw: Optional[str] = None


class PastProjectUpdate(BaseModel):
    """Update a past project."""

    title: Optional[str] = Field(None, min_length=1, max_length=500)
    abstract: Optional[str] = Field(None, min_length=10)
    batch: Optional[str] = Field(None, pattern=r"^\d{4}[FS]$")
    supervisor: Optional[str] = None
    primary_category_id: Optional[int] = None
    secondary_category_id: Optional[int] = None
    project_type: Optional[str] = Field(
        None, pattern=r"^(research|product_service|both|unclear)$"
    )
    status: Optional[str] = Field(
        None, pattern=r"^(pending|processing|completed|review_required|failed)$"
    )
    needs_review: Optional[bool] = None
    review_notes: Optional[str] = None


# ── Response Schemas ─────────────────────────────────────────────────────────


class PastProjectResponse(BaseModel):
    """Past project response."""

    id: int
    ref_code: Optional[str]
    batch: str
    title: str
    project_type: Optional[str]
    abstract: str
    abstract_words: int
    content_hash: str
    supervisor: Optional[str]
    primary_category_id: Optional[int]
    secondary_category_id: Optional[int]
    status: str
    needs_review: bool
    review_notes: Optional[str]
    duplicate_of_id: Optional[int]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ImportBatchResponse(BaseModel):
    """Import batch response."""

    id: int
    file_name: str
    batch: Optional[str]
    total_rows: int
    created_count: int
    duplicate_count: int
    failed_count: int
    status: str
    uploaded_by: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True
