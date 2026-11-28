"""
IdeaScope – Past project (abstracts) schemas.
Owner: Member 3 (Sarmad Arshad)

Request/response shapes for past project management endpoints.
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ── Request schemas ───────────────────────────────────────────────────────────
class PastProjectCreate(BaseModel):
    """Admin manually adds one past project."""

    raw_title: str = Field(..., min_length=1, max_length=500)
    raw_abstract: str = Field(..., min_length=1)
    year: int = Field(..., ge=2000, le=2100)
    category_id: int | None = None
    sdg_numbers: list[int] = Field(default_factory=list)


class PastProjectUpdate(BaseModel):
    """Admin edits past project metadata (not AI fields)."""

    raw_title: str | None = Field(None, min_length=1, max_length=500)
    raw_abstract: str | None = None
    year: int | None = Field(None, ge=2000, le=2100)
    category_id: int | None = None
    sdg_numbers: list[int] | None = None


class PastProjectImport(BaseModel):
    """Excel/CSV import request (file uploaded separately)."""

    # File is uploaded via multipart/form-data, not in JSON body
    pass


# ── Response schemas ──────────────────────────────────────────────────────────
class PastProjectResponse(BaseModel):
    """Single past project detail."""

    id: int
    raw_title: str
    raw_abstract: str
    year: int
    category_id: int | None
    sdg_numbers: list[int]
    import_batch_id: int | None
    created_at: datetime
    updated_at: datetime
    # AI fields (owned by M1, included here for completeness):
    # extracted_title: str | None = None
    # extracted_abstract: str | None = None
    # extracted_category_id: int | None = None
    # extraction_done: bool = False

    model_config = {"from_attributes": True}


class PastProjectListItem(BaseModel):
    """List view (lighter than full response)."""

    id: int
    raw_title: str
    year: int
    category_id: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PastProjectListResponse(BaseModel):
    """Paginated list of past projects."""

    items: list[PastProjectListItem]
    total: int
    page: int
    page_size: int


class ImportBatchResponse(BaseModel):
    """Import batch status and counts."""

    id: int
    filename: str
    status: str
    total_rows: int
    inserted: int
    duplicates: int
    failed: int
    error: str | None
    imported_by: int
    created_at: datetime
    finished_at: datetime | None

    model_config = {"from_attributes": True}
