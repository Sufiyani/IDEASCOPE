"""
IdeaScope – dashboard notifications (Member 1, planned for Member 2).

Written in the same transaction as the event (analysis ready, proposal generated,
proposal submitted, decision recorded), so a message never exists without its event.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.constants import ROLE_ADMIN
from app.models.group import GroupMember
from app.models.project_record import Notification
from app.models.user import User


def notify_users(db: Session, user_ids, kind: str, title: str, body: str = "", link: str = ""):
    for uid in sorted(set(user_ids)):
        db.add(
            Notification(user_id=uid, kind=kind, title=title, body=body or None, link=link or None)
        )


def notify_group(db: Session, group_id: int, kind: str, title: str, body: str = "", link: str = ""):
    members = db.scalars(select(GroupMember.user_id).where(GroupMember.group_id == group_id))
    notify_users(db, list(members), kind, title, body, link)


def notify_admins(db: Session, kind: str, title: str, body: str = "", link: str = ""):
    admins = db.scalars(select(User.id).where(User.role == ROLE_ADMIN, User.is_active.is_(True)))
    notify_users(db, list(admins), kind, title, body, link)


def list_mine(db: Session, user, limit: int = 30) -> dict:
    items = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.id.desc())
        .limit(min(limit, 100))
    ).all()
    unread = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return {"unread": unread or 0, "items": items}


def mark_read(db: Session, notification_id: int, user) -> Notification:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(status_code=404, detail="notification_not_found")
    if n.read_at is None:
        n.read_at = datetime.now(UTC)
        db.commit()
        db.refresh(n)
    return n


def mark_all_read(db: Session, user) -> int:
    result = db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
    return result.rowcount or 0
