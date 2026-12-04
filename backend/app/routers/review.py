"""
IdeaScope – committee review: queue, decision, correction, history.
Owner: Member 1 (planned for Members 2 and 3). The AI parts are in routers/reports.py.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, require_admin
from app.models.user import User
from app.schemas.decisions import (
    DecisionCorrect,
    DecisionCreate,
    DecisionOut,
    StudentDecisionOut,
)
from app.schemas.proposals import ProposalResponse
from app.services import decision_service

router = APIRouter(tags=["review"])

DB = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/proposals/{proposal_id}/submit", response_model=ProposalResponse)
def submit_proposal(proposal_id: int, db: DB, current_user: CurrentUser):
    """Submit the newest generated version to the committee; editing is locked afterwards."""
    return decision_service.submit(db, proposal_id, current_user)


@router.get("/proposals/{proposal_id}/decision", response_model=StudentDecisionOut)
def get_decision(proposal_id: int, db: DB, current_user: CurrentUser):
    """The committee's current decision (group members and admins)."""
    return decision_service.decision_for_group(db, proposal_id, current_user)


@router.get("/review/queue")
def review_queue(db: DB, admin: Admin, status_filter: str | None = None, year: int | None = None):
    """Submitted and decided proposals, oldest submission first."""
    return decision_service.queue(db, admin, status_filter, year)


@router.post(
    "/review/proposals/{proposal_id}/decision",
    response_model=DecisionOut,
    status_code=status.HTTP_201_CREATED,
)
def record_decision(proposal_id: int, body: DecisionCreate, db: DB, admin: Admin):
    """Record the committee decision on a submitted proposal."""
    return decision_service.record(db, proposal_id, body, admin)


@router.patch("/review/proposals/{proposal_id}/decision", response_model=DecisionOut)
def correct_decision(proposal_id: int, body: DecisionCorrect, db: DB, admin: Admin):
    """Correct the current decision (reason required); the old one stays in the history."""
    return decision_service.correct(db, proposal_id, body, admin)


@router.get("/review/proposals/{proposal_id}/decisions", response_model=list[DecisionOut])
def decision_history(proposal_id: int, db: DB, admin: Admin):
    """Every decision and correction of this proposal, newest first."""
    return decision_service.history(db, proposal_id, admin)
