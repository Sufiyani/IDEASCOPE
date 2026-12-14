"""Database side of the AI: the two worker jobs and the knowledge-base loader.

- process_abstract (job target = past_projects.id): Claude extraction of one
  abstract, its features, category and SDGs, plus the embeddings, saved in
  past_projects / past_project_features / past_project_sdgs.
- analyze_proposal (job target = proposals.id): the full idea analysis
  (app.ai.pipelines.analyze_idea) saved as a Readiness Report in analyses,
  similar_matches and suggestions.

Every Claude call is also written to llm_usage. The provider already retries an
invalid answer three times, so when a call still fails the job is marked as
used up before the error is raised: the worker then fails the job instead of
retrying it, and no paid call is repeated.

The worker registry imports `handle_process_abstract` and `handle_analyze_proposal`
from app.ai.pipelines, which forwards to the functions here.
"""

from __future__ import annotations

from dataclasses import asdict

import numpy as np
from sqlalchemy import delete, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, get_embedder
from app.ai.extraction import (
    AbstractExtraction,
    abstract_search_text,
    extract_abstract,
    idea_search_text,
)
from app.ai.pipelines import KnowledgeBase, PastProject, QuotaContext, analyze_idea
from app.ai.providers.base import LLMError, LLMProvider, LLMUsage
from app.ai.providers.factory import get_provider
from app.ai.search import InMemoryIndex
from app.core.constants import MAX_JOB_ATTEMPTS
from app.models.ai import Analysis, LLMUsageRow, PastProjectFeature, SimilarMatch, Suggestion
from app.models.category import Category
from app.models.past_project import PastProject as PastProjectRow
from app.models.past_project_sdg import past_project_sdgs
from app.models.proposal import Proposal

ACCEPTED_STATUSES = ("accepted", "accepted_with_modifications")


# ── helpers ──────────────────────────────────────────────────────────────────


def _record_usage(db: Session, usage: list[LLMUsage | None], job_id: int | None) -> None:
    for u in usage:
        if u is None:
            continue
        db.add(
            LLMUsageRow(
                job_id=job_id,
                task=u.task,
                model=u.model,
                input_tokens=u.input_tokens,
                output_tokens=u.output_tokens,
                attempts=u.attempts,
                success=u.success,
                cost=round(u.cost, 6),
            )
        )


def _category_ids(db: Session) -> dict[str, int]:
    return {c.name: c.id for c in db.scalars(select(Category))}


def _problem_text(problem: str, objectives: list[str]) -> str:
    return " ".join([problem, *objectives]).strip()


def _vector_or_none(embedder: Embedder, value: str) -> list[float] | None:
    return embedder.encode_one(value).tolist() if value.strip() else None


def _stop_retries(job) -> None:
    """Make the worker fail this job instead of retrying it (a retry would pay again)."""
    if job is not None:
        job.attempts = MAX_JOB_ATTEMPTS


# ── process_abstract ─────────────────────────────────────────────────────────


def process_past_project(
    db: Session,
    project: PastProjectRow,
    provider: LLMProvider,
    embedder: Embedder,
    job_id: int | None = None,
) -> AbstractExtraction:
    """Extract, classify and embed one past project, and save everything (no commit)."""
    extraction, usage = extract_abstract(
        project.title, project.abstract, project.sdg_raw or "", provider
    )
    _record_usage(db, [usage], job_id)

    categories = _category_ids(db)
    project.extracted = extraction.model_dump()
    project.problem = extraction.problem or None
    project.method = extraction.method or None
    project.primary_category_id = categories.get(extraction.primary_category)
    project.secondary_category_id = categories.get(extraction.secondary_category)

    # SDGs: Claude's choice replaces earlier Claude rows; rows from the file or the admin stay
    db.execute(
        delete(past_project_sdgs).where(
            past_project_sdgs.c.past_project_id == project.id,
            past_project_sdgs.c.source == "claude",
        )
    )
    for number in dict.fromkeys(extraction.sdgs):
        db.execute(
            insert(past_project_sdgs)
            .values(past_project_id=project.id, sdg_number=number, source="claude")
            .on_conflict_do_nothing()
        )

    # features with their embeddings
    db.execute(delete(PastProjectFeature).where(PastProjectFeature.past_project_id == project.id))
    if extraction.features:
        vectors = embedder.encode([f"{f.name}: {f.description}" for f in extraction.features])
        for feature, vector in zip(extraction.features, vectors):
            db.add(
                PastProjectFeature(
                    past_project_id=project.id,
                    name=feature.name,
                    description=feature.description,
                    is_generic=feature.is_generic,
                    evidence=feature.evidence,
                    embedding=np.asarray(vector).tolist(),
                )
            )

    project.emb_abstract = embedder.encode_one(
        abstract_search_text(project.title, extraction)
    ).tolist()
    project.emb_problem = _vector_or_none(
        embedder, _problem_text(extraction.problem, extraction.objectives)
    )
    project.emb_method = _vector_or_none(embedder, extraction.method)
    project.status = "completed"
    return extraction


def handle_process_abstract(db: Session, job) -> None:
    project = db.get(PastProjectRow, job.target_id)
    if project is None:
        _stop_retries(job)
        raise ValueError(f"past project {job.target_id} not found")
    project.status = "processing"
    db.commit()
    try:
        extraction = process_past_project(db, project, get_provider(), get_embedder(), job.id)
    except LLMError as error:
        db.rollback()
        project.status = "review_required"
        project.needs_review = True
        project.review_notes = f"AI extraction failed: {error}"
        _stop_retries(job)
        db.commit()
        raise
    job.result = {
        "features": len(extraction.features),
        "primary_category": extraction.primary_category,
        "sdgs": list(extraction.sdgs),
    }
    db.commit()


# ── analyze_proposal ─────────────────────────────────────────────────────────


def load_knowledge_base(db: Session) -> KnowledgeBase:
    """Every processed past project with its extraction and search vector."""
    rows = db.scalars(
        select(PastProjectRow)
        .where(
            PastProjectRow.status == "completed",
            PastProjectRow.emb_abstract.is_not(None),
            PastProjectRow.hidden.is_(False),  # admin hid the batch
        )
        .order_by(PastProjectRow.id)
    ).all()
    projects = [
        PastProject(
            id=str(r.id),
            title=r.title,
            abstract=r.abstract,
            extraction=AbstractExtraction.model_validate(r.extracted),
        )
        for r in rows
    ]
    if not projects:
        return KnowledgeBase(
            projects={}, index=InMemoryIndex(ids=[], texts=[], vectors=np.zeros((0, 1024)))
        )
    vectors = np.vstack([np.asarray(r.emb_abstract, dtype=np.float32) for r in rows])
    texts = [abstract_search_text(p.title, p.extraction) for p in projects]
    return KnowledgeBase(
        projects={p.id: p for p in projects},
        index=InMemoryIndex(ids=[p.id for p in projects], texts=texts, vectors=vectors),
    )


def load_quota_context(db: Session, year: int) -> QuotaContext | None:
    """Yearly limits (quotas table, Database Design 4.20) and this year's accepted counts.

    Returns None when the quotas table does not have the designed columns yet, so
    the analysis still runs without quota warnings.
    """
    try:
        with db.begin_nested():
            limits = db.execute(
                text(
                    "SELECT q.kind, c.name, q.sdg_number, q.max_count FROM quotas q "
                    "LEFT JOIN categories c ON c.id = q.category_id WHERE q.year = :year"
                ),
                {"year": year},
            ).all()
            accepted_categories = db.execute(
                text(
                    "SELECT c.name, count(*) FROM proposals p "
                    "JOIN final_scopes f ON f.proposal_id = p.id "
                    "JOIN categories c ON c.id = f.primary_category_id "
                    "WHERE p.year = :year AND p.status = ANY(:accepted) GROUP BY c.name"
                ),
                {"year": year, "accepted": list(ACCEPTED_STATUSES)},
            ).all()
            accepted_sdgs = db.execute(
                text(
                    "SELECT s.sdg_number, count(*) FROM proposals p "
                    "JOIN final_scopes f ON f.proposal_id = p.id "
                    "JOIN final_scope_sdgs s ON s.final_scope_id = f.id "
                    "WHERE p.year = :year AND p.status = ANY(:accepted) GROUP BY s.sdg_number"
                ),
                {"year": year, "accepted": list(ACCEPTED_STATUSES)},
            ).all()
    except SQLAlchemyError:
        return None
    return QuotaContext(
        accepted_categories=dict(accepted_categories),
        accepted_sdgs={int(n): c for n, c in accepted_sdgs},
        category_limits={name: m for kind, name, _, m in limits if kind == "category" and name},
        sdg_limits={int(n): m for kind, _, n, m in limits if kind == "sdg" and n is not None},
    )


def _form_for_ai(form_data: dict | None) -> tuple[dict[str, str], str, list[int]]:
    """Form fields as text for the Idea Profile, plus the students' own category and SDGs."""
    form_data = dict(form_data or {})
    category = str(form_data.pop("category", "") or "")
    sdgs = [int(n) for n in form_data.pop("sdgs", []) or [] if str(n).isdigit()]
    form = {
        key: "; ".join(map(str, value)) if isinstance(value, list) else str(value)
        for key, value in form_data.items()
        if value not in (None, "", [])
    }
    return form, category, sdgs


def analyze_proposal(
    db: Session,
    proposal: Proposal,
    provider: LLMProvider,
    embedder: Embedder,
    job_id: int | None = None,
) -> Analysis:
    """Run the analysis for one proposal and save the Readiness Report (no commit)."""
    form, student_category, student_sdgs = _form_for_ai(proposal.form_data)
    if proposal.input_mode == "upload" and (proposal.report_text or "").strip():
        # the students chose their uploaded report: the AI reads all of it, not the form
        idea_text = proposal.report_text
        form = {"title": proposal.title}
        student_category, student_sdgs = "", []  # the form's choices belong to the form
        if proposal.project_type:
            form["project_type"] = proposal.project_type
    else:
        idea_text = proposal.idea_text or form.get("description", "") or proposal.title
    report = analyze_idea(
        idea_text,
        form,
        load_knowledge_base(db),
        provider,
        embedder,
        quota=load_quota_context(db, proposal.year),
        student_category=student_category,
        student_sdgs=student_sdgs,
    )
    _record_usage(db, report.usage, job_id)

    categories = _category_ids(db)
    profile = report.profile
    db.execute(
        update(Analysis)
        .where(Analysis.proposal_id == proposal.id, Analysis.is_latest.is_(True))
        .values(is_latest=False)
    )
    analysis = Analysis(
        proposal_id=proposal.id,
        job_id=job_id,
        idea_profile=profile.model_dump(),
        emb_idea=embedder.encode_one(idea_search_text(profile)).tolist(),
        emb_problem=_vector_or_none(embedder, _problem_text(profile.problem, profile.objectives)),
        emb_method=_vector_or_none(embedder, profile.method),
        score=report.score,
        band=report.band,
        no_similar_project=report.no_similar_project,
        primary_category_id=categories.get(report.classification.primary_category),
        secondary_category_id=categories.get(report.classification.secondary_category),
        sdgs=[s.model_dump() for s in report.classification.sdgs],
        category_reason=report.classification.category_reason,
        quota_status=[{**asdict(w), "message": w.message} for w in report.quota_warnings],
        report=report.to_dict(),
        is_latest=True,
    )
    for rank, similar in enumerate(report.similar, start=1):
        analysis.matches.append(
            SimilarMatch(
                match_type="past_project",
                past_project_id=int(similar.project_id),
                rank=rank,
                cosine=round(similar.cosine, 4),
                score=similar.score.score if similar.score else None,
                band=similar.score.band if similar.score else None,
                score_breakdown=(
                    {
                        "dimensions": similar.score.dimensions,
                        "weights_used": similar.score.weights_used,
                    }
                    if similar.score
                    else {}
                ),
                feature_matrix=(
                    [asdict(m) for m in similar.comparison.matches] if similar.comparison else []
                ),
            )
        )
    for checked in report.suggestions:
        s = checked.suggestion
        analysis.suggestions.append(
            Suggestion(
                kind=s.type,
                title=s.title,
                description=s.description,
                reason=s.reason,
                related_feature=s.related_feature or None,
                difficulty=s.difficulty,
                resources=list(s.resources),
                risk=s.risk or None,
                source="ai",
                shown=checked.shown,
                overlaps_with=checked.overlaps_with or None,
            )
        )
    db.add(analysis)
    proposal.status = "analyzed"
    return analysis


def _notify(db: Session, proposal: Proposal, kind: str, title: str, body: str, link: str) -> None:
    from app.services.notification_service import notify_group

    notify_group(db, proposal.group_id, kind, title, body, link)


def handle_analyze_proposal(db: Session, job) -> None:
    proposal = db.get(Proposal, job.target_id)
    if proposal is None:
        _stop_retries(job)
        raise ValueError(f"proposal {job.target_id} not found")
    proposal.status = "analyzing"
    db.commit()
    try:
        analysis = analyze_proposal(db, proposal, get_provider(), get_embedder(), job.id)
        db.flush()
    except LLMError:
        db.rollback()
        proposal.status = "draft"
        _stop_retries(job)
        _notify(
            db,
            proposal,
            "analysis_failed",
            "The analysis could not finish",
            "Please press Analyze again.",
            "/idea",
        )
        db.commit()
        raise
    job.result = {"analysis_id": analysis.id, "score": float(analysis.score), "band": analysis.band}
    _notify(
        db, proposal, "analysis_ready", "Your Readiness Report is ready", proposal.title, "/report"
    )
    db.commit()
