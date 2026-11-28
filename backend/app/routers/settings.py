"""
IdeaScope – Settings router.
Owner: Member 3 (Sarmad Arshad)

Admin endpoints for system settings management.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_admin
from app.models.user import User
from app.schemas.settings import SettingResponse, SettingsListResponse, SettingUpsert
from app.services.settings_service import get_all_settings, upsert_setting

router = APIRouter(tags=["Settings"])


@router.get("/settings", response_model=SettingsListResponse, summary="List all settings")
def list_settings(
    db: Session = Depends(get_db),
    _user: User = Depends(require_admin),
):
    """
    Admin: retrieve all system settings.
    """
    settings_list = get_all_settings(db)
    return SettingsListResponse(settings=settings_list)


@router.put("/settings/{key}", response_model=SettingResponse, summary="Update setting")
def update_setting(
    key: str,
    data: SettingUpsert,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    """
    Admin: create or update a system setting.
    """
    setting = upsert_setting(db, key, data.value, data.description)
    db.commit()
    return setting
