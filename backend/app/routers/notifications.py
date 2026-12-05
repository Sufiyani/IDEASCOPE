"""
IdeaScope – notifications, Project Record and the audit log list.
Owner: Member 1 (planned for Member 2 in work distribution v1.1).
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, require_admin
from app.models.audit_log import AuditLog
from app.models.user import User
from app.services import notification_service, project_record_service

router = APIRouter(tags=["notifications"])

DB = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
Admin = Annotated[User, Depends(require_admin)]


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    title: str
    body: str | None
    link: str | None
    read_at: datetime | None
    created_at: datetime


class NotificationList(BaseModel):
    unread: int
    items: list[NotificationOut]


class ProjectRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    proposal_id: int
    stage: str
    approved_scope: dict[str, Any]
    conditions: list[str]
    created_at: datetime
    updated_at: datetime


@router.get("/notifications", response_model=NotificationList)
def my_notifications(db: DB, current_user: CurrentUser, limit: int = 30):
    """My newest notifications and how many are unread."""
    return notification_service.list_mine(db, current_user, limit)


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, db: DB, current_user: CurrentUser):
    return notification_service.mark_read(db, notification_id, current_user)


@router.post("/notifications/read-all")
def mark_all_read(db: DB, current_user: CurrentUser):
    return {"marked": notification_service.mark_all_read(db, current_user)}


@router.get("/proposals/{proposal_id}/project-record", response_model=ProjectRecordOut)
def project_record(proposal_id: int, db: DB, current_user: CurrentUser):
    """The approved scope saved when the proposal was accepted (group members and admins)."""
    return project_record_service.get_for_proposal(db, proposal_id, current_user)


@router.get("/audit-logs")
def audit_logs(
    db: DB,
    admin: Admin,
    action: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """Who did what and when (admin). action filters by prefix, e.g. 'decision.'."""
    query = select(AuditLog, User.full_name, User.username).outerjoin(
        User, User.id == AuditLog.actor_id
    )
    count = select(func.count()).select_from(AuditLog)
    if action:
        query = query.where(AuditLog.action.startswith(action))
        count = count.where(AuditLog.action.startswith(action))
    rows = db.execute(
        query.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "total": db.scalar(count) or 0,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": log.id,
                "created_at": log.created_at,
                "actor": name or ("system" if log.actor_id is None else f"user {log.actor_id}"),
                "actor_login": login,
                "action": log.action,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "details": log.details,
            }
            for log, name, login in rows
        ],
    }
