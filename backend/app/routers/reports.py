"""
IdeaScope – Readiness Report and feature suggestion endpoints.
Owner: Member 1 (M Naqi Rahmani)

GET   /proposals/{id}/report                 latest Readiness Report
GET   /proposals/{id}/suggestions            feature suggestions of the latest analysis
PATCH /proposals/{id}/suggestions/{sid}      accept, reject or modify one suggestion
POST  /proposals/{id}/generate               start proposal generation (returns a job id)
GET   /review/proposals/{id}/ai              admin: recommendation, same-batch, quotas, questions
GET   /review/proposals/{id}/defense-questions  admin: suggested defense questions
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.schemas.reports import SuggestionDecision
from app.services import report_service, review_ai_service

router = APIRouter(tags=["Readiness Report"])


@router.get("/proposals/{proposal_id}/report")
def get_report(proposal_id: int, db: Session = Depends(get_db), actor=Depends(get_current_user)):
    return report_service.get_report(db, proposal_id, actor)


@router.get("/proposals/{proposal_id}/suggestions")
def list_suggestions(
    proposal_id: int, db: Session = Depends(get_db), actor=Depends(get_current_user)
):
    return report_service.list_suggestions(db, proposal_id, actor)


@router.patch("/proposals/{proposal_id}/suggestions/{suggestion_id}")
def decide_suggestion(
    proposal_id: int,
    suggestion_id: int,
    body: SuggestionDecision,
    db: Session = Depends(get_db),
    actor=Depends(get_current_user),
):
    return report_service.decide_suggestion(db, proposal_id, suggestion_id, body, actor)


@router.post("/proposals/{proposal_id}/generate", status_code=202)
def start_generation(
    proposal_id: int, db: Session = Depends(get_db), actor=Depends(get_current_user)
):
    return report_service.start_generation(db, proposal_id, actor)


@router.get("/review/proposals/{proposal_id}/ai", tags=["Review (AI)"])
def review_ai(proposal_id: int, db: Session = Depends(get_db), actor=Depends(get_current_user)):
    return review_ai_service.get_review_ai(db, proposal_id, actor)


@router.get("/review/proposals/{proposal_id}/defense-questions", tags=["Review (AI)"])
def defense_questions(
    proposal_id: int, db: Session = Depends(get_db), actor=Depends(get_current_user)
):
    return review_ai_service.get_defense_questions(db, proposal_id, actor)
