"""
IdeaScope – AI side of the admin review page (Agent 2): recommendation, same-batch
duplicates, current quota status and the suggested defense questions.
Owner: Member 1 (M Naqi Rahmani)

Everything except the defense questions is computed live on each request (pure
code and one pgvector query, no LLM call), because it changes while the batch
grows: other groups submit similar ideas, and quotas fill up as proposals are
accepted. Member 3's GET /review/proposals/{id} can call `review_ai(db, proposal)`.

Privacy: admins see the other proposals' titles and groups; students only learn
that "a similar idea exists in this batch" (`similar_idea_in_batch`).
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.ai.classification import QuotaWarning, quota_warnings
from app.ai.jobs import load_quota_context
from app.ai.review import SAME_BATCH_SIMILAR, Recommendation, SameBatchMatch, recommend
from app.core.constants import ROLE_ADMIN
from app.models.ai import Analysis
from app.models.category import Category
from app.models.final_scope import FinalScope
from app.models.past_project import PastProject
from app.models.proposal import Proposal

SAME_BATCH_SQL = text(
    """
    SELECT p.id, p.title, g.name, p.status,
           1 - (a.emb_idea <=> CAST(:vector AS vector)) AS cosine
    FROM analyses a
    JOIN proposals p ON p.id = a.proposal_id
    JOIN groups g ON g.id = p.group_id
    WHERE a.is_latest AND a.emb_idea IS NOT NULL
      AND p.year = :year AND p.group_id <> :group_id AND p.id <> :proposal_id
      AND p.status NOT IN ('draft', 'disapproved')
    ORDER BY a.emb_idea <=> CAST(:vector AS vector)
    LIMIT 10
    """
)


def latest_analysis(db: Session, proposal_id: int) -> Analysis | None:
    return db.scalar(
        select(Analysis).where(Analysis.proposal_id == proposal_id, Analysis.is_latest.is_(True))
    )


def same_batch_matches(db: Session, proposal: Proposal, analysis: Analysis) -> list[SameBatchMatch]:
    """This year's proposals of other groups whose idea is close to this one."""
    if analysis.emb_idea is None:
        return []
    vector = "[" + ",".join(f"{float(x):.6f}" for x in analysis.emb_idea) + "]"
    rows = db.execute(
        SAME_BATCH_SQL,
        {
            "vector": vector,
            "year": proposal.year,
            "group_id": proposal.group_id,
            "proposal_id": proposal.id,
        },
    ).all()
    return [
        SameBatchMatch(pid, title, group, status, round(float(cosine), 4))
        for pid, title, group, status, cosine in rows
        if cosine >= SAME_BATCH_SIMILAR
    ]


def current_quota(db: Session, proposal: Proposal, analysis: Analysis) -> list[QuotaWarning]:
    """Quota status for the group's confirmed category and SDGs (else the AI's suggestion)."""
    context = load_quota_context(db, proposal.year)
    if context is None:
        return []
    scope = db.scalar(
        select(FinalScope)
        .where(FinalScope.proposal_id == proposal.id)
        .order_by(FinalScope.id.desc())
    )
    if scope is not None:
        category = db.get(Category, scope.primary_category_id)
        category_name = category.name if category else ""
        sdgs = sorted({s.number for s in scope.sdgs})
    else:
        category_name = (analysis.report.get("classification") or {}).get("primary_category", "")
        sdgs = [int(s["number"]) for s in analysis.sdgs or [] if "number" in s]
    return quota_warnings(
        category_name,
        sdgs,
        context.accepted_categories,
        context.accepted_sdgs,
        context.category_limits,
        context.sdg_limits,
    )


def _closest_title(db: Session, analysis: Analysis) -> str | None:
    closest = (analysis.report or {}).get("closest_project_id")
    if closest is None or not str(closest).isdigit():
        return None
    project = db.get(PastProject, int(closest))
    return project.title if project else None


def review_ai(db: Session, proposal: Proposal) -> dict | None:
    """The AI panel of the review page, or None when the proposal has no analysis."""
    analysis = latest_analysis(db, proposal.id)
    if analysis is None:
        return None
    rec, same_batch, quota, closest = _recommendation(db, proposal, analysis)
    return {
        "proposal_id": proposal.id,
        "proposal_status": proposal.status,
        "analysis_id": analysis.id,
        "score": float(analysis.score),
        "band": analysis.band,
        "closest_project": closest,
        "no_similar_project": analysis.no_similar_project,
        "recommendation": rec.to_dict(),
        "same_batch": [
            {
                "proposal_id": m.proposal_id,
                "title": m.title,
                "group_name": m.group_name,
                "status": m.status,
                "cosine": m.cosine,
                "possible_duplicate": m.possible_duplicate,
            }
            for m in same_batch
        ],
        "quota_warnings": [
            {
                "kind": w.kind,
                "name": w.name,
                "accepted": w.accepted,
                "limit": w.limit,
                "level": w.level,
                "message": w.message,
            }
            for w in quota
        ],
        "defense_questions": analysis.defense_questions or [],
        "defense_generated_at": (
            analysis.defense_generated_at.isoformat() if analysis.defense_generated_at else None
        ),
    }


def _recommendation(
    db: Session, proposal: Proposal, analysis: Analysis
) -> tuple[Recommendation, list[SameBatchMatch], list[QuotaWarning], str | None]:
    same_batch = same_batch_matches(db, proposal, analysis)
    quota = current_quota(db, proposal, analysis)
    closest = _closest_title(db, analysis)
    rec = recommend(
        float(analysis.score),
        analysis.band,
        closest,
        analysis.no_similar_project,
        quota,
        same_batch,
    )
    return rec, same_batch, quota, closest


def recommendation_for(db: Session, proposal: Proposal, analysis: Analysis) -> Recommendation:
    return _recommendation(db, proposal, analysis)[0]


def similar_idea_in_batch(db: Session, proposal: Proposal, analysis: Analysis) -> bool:
    """What a student may know: only whether a similar idea exists in this batch."""
    return bool(same_batch_matches(db, proposal, analysis))


# ── endpoint helpers (admins only) ───────────────────────────────────────────


def _admin_proposal(db: Session, proposal_id: int, actor) -> Proposal:
    if actor.role != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="admin_only")
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")
    return proposal


def get_review_ai(db: Session, proposal_id: int, actor) -> dict:
    result = review_ai(db, _admin_proposal(db, proposal_id, actor))
    if result is None:
        raise HTTPException(status_code=404, detail="analysis_not_found")
    return result


def get_defense_questions(db: Session, proposal_id: int, actor) -> dict:
    proposal = _admin_proposal(db, proposal_id, actor)
    analysis = latest_analysis(db, proposal.id)
    if analysis is None or analysis.defense_questions is None:
        raise HTTPException(status_code=404, detail="defense_questions_not_generated")
    return {
        "proposal_id": proposal.id,
        "questions": analysis.defense_questions,
        "generated_at": (
            analysis.defense_generated_at.isoformat() if analysis.defense_generated_at else None
        ),
    }
