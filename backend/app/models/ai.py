"""
IdeaScope – AI tables (Member 1): Database Design v1.1 sections 4.10, 4.13–4.15, 4.25.

- past_project_features: features Claude found in each past abstract (core or generic).
- analyses: one Readiness Report per analysis run of a proposal.
- similar_matches: the closest past projects of an analysis, with the feature comparison.
- suggestions: feature suggestions of an analysis and the student's decision on each.
- llm_usage: every Claude call (tokens and estimated cost).

Differences from the design document (to be written back into it):
- suggestions stores the suggestion as the AI produces it (kind, title, description,
  related_feature, resources, risk) instead of one `text` column, plus `shown` and
  `overlaps_with` from the code check that hides suggestions too close to past work.
- analyses keeps the full report JSON (`report`) next to the queryable columns, so the
  report endpoint returns exactly what was computed; `no_similar_project` is a column.
- llm_usage also stores `attempts` and the estimated `cost`.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

NOW = text("now()")


class PastProjectFeature(Base):
    __tablename__ = "past_project_features"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    past_project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("past_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_generic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024))


class Analysis(Base):
    __tablename__ = "analyses"
    __table_args__ = (
        CheckConstraint("band IN ('safe', 'warning', 'high_risk')", name="ck_analyses_band"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_analyses_score"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    proposal_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("jobs.id"))
    idea_profile: Mapped[dict] = mapped_column(JSONB, nullable=False)
    emb_idea: Mapped[list[float] | None] = mapped_column(Vector(1024))
    emb_problem: Mapped[list[float] | None] = mapped_column(Vector(1024))
    emb_method: Mapped[list[float] | None] = mapped_column(Vector(1024))
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    band: Mapped[str] = mapped_column(Text, nullable=False)
    no_similar_project: Mapped[bool] = mapped_column(Boolean, nullable=False)
    primary_category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id")
    )
    secondary_category_id: Mapped[int | None] = mapped_column(
        SmallInteger, ForeignKey("categories.id")
    )
    sdgs: Mapped[list] = mapped_column(JSONB, nullable=False)
    category_reason: Mapped[str | None] = mapped_column(Text)
    quota_status: Mapped[list] = mapped_column(JSONB, nullable=False)
    batch_similar: Mapped[dict | None] = mapped_column(JSONB)
    report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    defense_questions: Mapped[list | None] = mapped_column(JSONB)  # admins only (migration 0008)
    defense_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_latest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=NOW
    )

    matches: Mapped[list[SimilarMatch]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", order_by="SimilarMatch.rank"
    )
    suggestions: Mapped[list[Suggestion]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan", order_by="Suggestion.id"
    )


class SimilarMatch(Base):
    __tablename__ = "similar_matches"
    __table_args__ = (
        CheckConstraint(
            "match_type IN ('past_project', 'same_batch')", name="ck_similar_matches_type"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    match_type: Mapped[str] = mapped_column(Text, nullable=False, default="past_project")
    past_project_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("past_projects.id", ondelete="SET NULL")
    )
    other_proposal_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("proposals.id", ondelete="SET NULL")
    )
    rank: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cosine: Mapped[Decimal | None] = mapped_column(Numeric(5, 4))
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    band: Mapped[str | None] = mapped_column(Text)
    score_breakdown: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    feature_matrix: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    analysis: Mapped[Analysis] = relationship(back_populates="matches")


class Suggestion(Base):
    __tablename__ = "suggestions"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('strengthen', 'new_feature', 'differentiate')", name="ck_suggestions_kind"
        ),
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_suggestions_diff"),
        CheckConstraint("source IN ('gap', 'paper', 'ai')", name="ck_suggestions_source"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected', 'modified')",
            name="ck_suggestions_status",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    analysis_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("analyses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    related_feature: Mapped[str | None] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False)
    resources: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    risk: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, nullable=False, default="ai")
    shown: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    overlaps_with: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    modified_text: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    analysis: Mapped[Analysis] = relationship(back_populates="suggestions")


class LLMUsageRow(Base):
    __tablename__ = "llm_usage"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    job_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("jobs.id", ondelete="SET NULL"), index=True
    )
    task: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False)
    attempts: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    cost: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=NOW
    )
