"""
IdeaScope – Settings service.
Owner: Member 3 (Sarmad Arshad)

Business logic for key-value system settings.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.setting import Setting
from app.schemas.settings import SettingResponse


def get_all_settings(db: Session) -> list[SettingResponse]:
    """Retrieve all settings."""
    stmt = select(Setting).order_by(Setting.key)
    rows = db.scalars(stmt).all()
    return [SettingResponse.model_validate(s) for s in rows]


def get_setting(db: Session, key: str) -> SettingResponse | None:
    """Retrieve one setting by key."""
    setting = db.get(Setting, key)
    if setting is None:
        return None
    return SettingResponse.model_validate(setting)


def upsert_setting(
    db: Session, key: str, value: str, description: str | None = None
) -> SettingResponse:
    """
    Admin creates or updates a setting.
    """
    setting = db.get(Setting, key)
    if setting is None:
        setting = Setting(key=key, value=value, description=description)
        db.add(setting)
    else:
        setting.value = value
        if description is not None:
            setting.description = description

    db.flush()
    return SettingResponse.model_validate(setting)


def get_setting_value(db: Session, key: str, default: str = "") -> str:
    """
    Helper: retrieve setting value or return default.
    Used by other modules to read configuration.
    """
    setting = db.get(Setting, key)
    if setting is None:
        return default
    return setting.value
