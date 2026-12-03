"""
IdeaScope – Readiness Report and feature suggestions (reads what the analyze_proposal job saved).
Owner: Member 1 (M Naqi Rahmani)

Access: members of the proposal's group and admins. Students see only the
suggestions that passed the overlap check (`shown`); admins see all of them.
A student can decide on suggestions only while the proposal is 'analyzed'
(before the Final Scope is confirmed).
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import JOB_TYPE_GENERATE_PROPOSAL, ROLE_ADMIN
from app.models.ai import Analysis, Suggestion
from app.models.final_scope import FinalScope
from app.models.group import GroupMember
from app.models.job import Job
from app.models.past_project import PastProject
from app.models.proposal import Proposal
from app.schemas.reports import SuggestionDecision
from app.services.review_ai_service import similar_idea_in_batch

EDITABLE_STATUSES = ("analyzed",)
GENERATABLE_STATUSES = ("scope_confirmed", "generated", "major_revision")


def _proposal_for(db: Session, proposal_id: int, actor) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="proposal_not_found")
    if actor.role != ROLE_ADMIN:
        member = db.scalar(
            select(GroupMember).where(
                GroupMember.group_id == proposal.group_id, GroupMember.user_id == actor.id
            )
        )
        if member is None:
            raise HTTPException(status_code=403, detail="forbidden")
    return proposal


def _latest_analysis(db: Session, proposal: Proposal) -> Analysis:
    analysis = db.scalar(
        select(Analysis).where(Analysis.proposal_id == proposal.id, Analysis.is_latest.is_(True))
    )
    if analysis is None:
        detail = "analysis_running" if proposal.status == "analyzing" else "analysis_not_found"
        raise HTTPException(status_code=404, detail=detail)
    return analysis


def _suggestion_out(s: Suggestion) -> dict:
    return {
        "id": s.id,
        "kind": s.kind,
        "title": s.title,
        "description": s.description,
        "reason": s.reason,
        "related_feature": s.related_feature,
        "difficulty": s.difficulty,
        "resources": s.resources,
        "risk": s.risk,
        "source": s.source,
        "shown": s.shown,
        "overlaps_with": s.overlaps_with,
        "status": s.status,
        "modified_text": s.modified_text,
        "decided_at": s.decided_at.isoformat() if s.decided_at else None,
    }


def _visible(suggestions: list[Suggestion], actor) -> list[Suggestion]:
    return suggestions if actor.role == ROLE_ADMIN else [s for s in suggestions if s.shown]


def get_report(db: Session, proposal_id: int, actor) -> dict:
    proposal = _proposal_for(db, proposal_id, actor)
    analysis = _latest_analysis(db, proposal)
    rows = db.execute(
        select(PastProject.id, PastProject.title, PastProject.batch).where(
            PastProject.id.in_([m.past_project_id for m in analysis.matches if m.past_project_id])
        )
    ).all()
    titles = {pid: title for pid, title, _ in rows}
    batches = {pid: batch for pid, _, batch in rows}
    report = analysis.report
    return {
        "proposal_id": proposal.id,
        "proposal_status": proposal.status,
        "analysis_id": analysis.id,
        "created_at": analysis.created_at.isoformat() if analysis.created_at else None,
        "score": float(analysis.score),
        "band": analysis.band,
        "no_similar_project": analysis.no_similar_project,
        "closest_project_id": report.get("closest_project_id"),
        "idea_profile": analysis.idea_profile,
        "similar_projects": [
            {
                "rank": m.rank,
                "past_project_id": m.past_project_id,
                "title": titles.get(m.past_project_id),
                "batch": batches.get(m.past_project_id),  # e.g. 2022F: shows the year built
                "cosine": float(m.cosine) if m.cosine is not None else None,
                "score": float(m.score) if m.score is not None else None,
                "band": m.band,
                "compared": bool(m.feature_matrix),
                "score_breakdown": m.score_breakdown,
                "feature_matrix": m.feature_matrix,
            }
            for m in analysis.matches
            if m.match_type == "past_project"
        ],
        "classification": report.get("classification"),
        "quota_warnings": analysis.quota_status,
        "suggestions": [_suggestion_out(s) for s in _visible(analysis.suggestions, actor)],
        # students learn only that a similar idea exists this year, never whose
        "similar_idea_in_batch": similar_idea_in_batch(db, proposal, analysis),
    }


def list_suggestions(db: Session, proposal_id: int, actor) -> list[dict]:
    proposal = _proposal_for(db, proposal_id, actor)
    analysis = _latest_analysis(db, proposal)
    return [_suggestion_out(s) for s in _visible(analysis.suggestions, actor)]


def decide_suggestion(
    db: Session, proposal_id: int, suggestion_id: int, body: SuggestionDecision, actor
) -> dict:
    proposal = _proposal_for(db, proposal_id, actor)
    if actor.role == ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="only_group_members_decide")
    if proposal.status not in EDITABLE_STATUSES:
        raise HTTPException(status_code=409, detail="suggestions_locked")
    analysis = _latest_analysis(db, proposal)
    suggestion = next((s for s in analysis.suggestions if s.id == suggestion_id), None)
    if suggestion is None or not suggestion.shown:
        raise HTTPException(status_code=404, detail="suggestion_not_found")

    suggestion.status = body.status
    suggestion.modified_text = body.modified_text if body.status == "modified" else None
    suggestion.decided_at = None if body.status == "pending" else datetime.now(UTC)
    db.commit()
    db.refresh(suggestion)
    return _suggestion_out(suggestion)


def start_generation(db: Session, proposal_id: int, actor) -> dict:
    """Queue the generate_proposal job (group members only; needs a confirmed Final Scope)."""
    from app.worker.queue import enqueue_job

    proposal = _proposal_for(db, proposal_id, actor)
    if actor.role == ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="only_group_members_generate")
    running = db.scalar(
        select(Job).where(
            Job.type == JOB_TYPE_GENERATE_PROPOSAL,
            Job.target_id == proposal.id,
            Job.status.in_(("queued", "running")),
        )
    )
    if running is not None or proposal.status == "generating":
        raise HTTPException(status_code=409, detail="generation_running")
    if proposal.status not in GENERATABLE_STATUSES:
        raise HTTPException(status_code=409, detail="final_scope_not_confirmed")
    if db.scalar(select(FinalScope.id).where(FinalScope.proposal_id == proposal.id)) is None:
        raise HTTPException(status_code=409, detail="final_scope_not_confirmed")
    job = enqueue_job(db, JOB_TYPE_GENERATE_PROPOSAL, proposal.id, created_by=actor.id)
    db.commit()
    return {"job_id": job.id, "status": job.status, "proposal_id": proposal.id}
