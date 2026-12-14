"""
IdeaScope – Proposals schemas.
Owner: Member 3 (Sarmad Arshad); authorization and Final Scope shape by Member 1.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# A whole proposal can list many features and objectives (one real report had 21 and 12).
MAX_SCOPE_FEATURES = 30
MAX_SCOPE_OBJECTIVES = 20

# ── Request Schemas ──────────────────────────────────────────────────────────


class ProposalCreate(BaseModel):
    """Create a new proposal for the student's own group.

    group_id and year are optional: the group is the student's own group and the
    year comes from the 'academic_year' setting. A different group_id is rejected.
    """

    group_id: int | None = None
    year: int | None = Field(None, ge=2020, le=2100)  # ignored; kept for old clients
    title: str = Field(..., min_length=1, max_length=500)
    project_type: str | None = Field(None, pattern=r"^(research|product_service)$")
    form_data: dict[str, Any] = Field(default_factory=dict)
    idea_text: str | None = Field(None, max_length=50_000)


class ProposalUpdate(BaseModel):
    """Students edit their idea. The status is never set here."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=500)
    project_type: str | None = Field(None, pattern=r"^(research|product_service)$")
    form_data: dict[str, Any] | None = None
    idea_text: str | None = Field(None, max_length=50_000)
    # which input the analysis reads; the other one is kept but not used
    input_mode: Literal["form", "upload"] | None = None


class FinalScopeFeature(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    source: Literal["student", "suggestion"] = "student"

    @field_validator("title", "description")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class FinalScopeFeatures(BaseModel):
    """Stored as {"features": [{title, description, source}]} in final_scopes.features."""

    features: list[FinalScopeFeature] = Field(..., min_length=1, max_length=MAX_SCOPE_FEATURES)

    @model_validator(mode="after")
    def _no_empty_or_duplicate(self) -> FinalScopeFeatures:
        titles = [f.title.lower() for f in self.features]
        if any(not t for t in titles):
            raise ValueError("feature title cannot be empty")
        if len(set(titles)) != len(titles):
            raise ValueError("feature titles must be unique")
        return self


class FinalScopeCreate(BaseModel):
    """Student confirms the Final Scope after the Readiness Report."""

    primary_category_id: int = Field(..., ge=1)
    secondary_category_id: int | None = Field(None, ge=1)
    sdg_numbers: list[int] = Field(..., min_length=1, max_length=17)
    features: FinalScopeFeatures
    objectives: list[str] = Field(default_factory=list, max_length=MAX_SCOPE_OBJECTIVES)

    @field_validator("sdg_numbers")
    @classmethod
    def _sdgs(cls, value: list[int]) -> list[int]:
        if any(n < 1 or n > 17 for n in value):
            raise ValueError("SDG numbers must be between 1 and 17")
        return sorted(set(value))

    @field_validator("objectives")
    @classmethod
    def _objectives(cls, value: list[str]) -> list[str]:
        cleaned = [o.strip() for o in value if o.strip()]
        if any(len(o) > 500 for o in cleaned):
            raise ValueError("an objective can have at most 500 characters")
        return cleaned

    @model_validator(mode="after")
    def _categories_differ(self) -> FinalScopeCreate:
        if self.secondary_category_id == self.primary_category_id:
            raise ValueError("secondary category must differ from the primary category")
        return self


# ── Response Schemas ─────────────────────────────────────────────────────────


class ProposalResponse(BaseModel):
    """Proposal response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    year: int
    title: str
    project_type: str | None
    form_data: dict[str, Any]
    idea_document_id: int | None
    idea_text: str | None
    input_mode: str = "form"
    # length only: the report text itself can be long and is never shown on the page
    report_words: int = 0
    status: str
    submitted_at: datetime | None
    submitted_version: int | None = None
    created_by: int
    created_at: datetime
    updated_at: datetime


class DocumentResponse(BaseModel):
    """Uploaded document (documents table, Design 4.12)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    proposal_id: int | None
    type: str
    version: int
    format: str
    file_name: str
    size_bytes: int
    created_by: int
    created_at: datetime


class IdeaUploadResponse(BaseModel):
    """Result of an idea file upload: the document and how much text was read from it.

    The whole text is kept as the report the analysis reads; no form field is filled."""

    document: DocumentResponse
    extracted_words: int
    proposal_status: str


class FinalScopeResponse(BaseModel):
    """Final scope response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    proposal_id: int
    primary_category_id: int
    secondary_category_id: int | None
    sdg_numbers: list[int]
    features: dict[str, Any]
    objectives: list[str]
    version: int
    is_current: bool
    confirmed_by: int | None
    confirmed_at: datetime
    created_at: datetime
    updated_at: datetime
