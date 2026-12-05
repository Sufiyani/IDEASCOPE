"""
IdeaScope – Settings router (system configuration).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.core.deps import get_current_user, get_db, require_admin
from app.models.user import User
from app.schemas.settings import SettingResponse, SettingUpdate
from app.services.settings_service import SettingsService

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=list[SettingResponse])
async def list_settings(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    skip: int = 0,
    limit: int = 100,
):
    """List all settings."""
    service = SettingsService(db)
    return service.list_settings(skip, limit)


@router.put("/{key}", response_model=SettingResponse)
async def update_setting(
    key: str,
    update_data: SettingUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_admin)],
):
    """Update a setting by key (creates if doesn't exist)."""
    service = SettingsService(db)
    updated = service.update_setting(key, update_data, current_user.id)
    if not updated:
        raise HTTPException(status_code=500, detail="Failed to update setting")
    write_audit(
        db,
        current_user.id,
        "settings.updated",
        "Setting",
        updated.id,
        {"key": key, "value": update_data.value},
    )
    db.commit()
    return updated
