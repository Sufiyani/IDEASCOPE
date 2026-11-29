"""
IdeaScope – Settings service (system configuration).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.setting import Setting
from app.schemas.settings import SettingUpdate


def get_setting_value(db: Session, key: str, default: str = "") -> str:
    """
    Helper function to get a setting value by key.
    Returns the setting value as a string, or the default if not found.
    """
    setting = db.query(Setting).filter(Setting.key == key).first()
    return setting.value if setting else default


class SettingsService:
    """Service for managing system settings."""

    def __init__(self, db: Session):
        self.db = db

    def list_settings(self, skip: int = 0, limit: int = 100) -> list[Setting]:
        """List all settings."""
        return self.db.query(Setting).offset(skip).limit(limit).all()

    def get_setting(self, key: str) -> Setting | None:
        """Get a setting by key."""
        return self.db.query(Setting).filter(Setting.key == key).first()

    def update_setting(self, key: str, data: SettingUpdate, updated_by: int) -> Setting | None:
        """Update a setting value."""
        setting = self.get_setting(key)

        if not setting:
            # Create new setting if it doesn't exist
            setting = Setting(
                key=key,
                value=data.value,
                description=data.description,
                updated_by=updated_by,
            )
            self.db.add(setting)
        else:
            # Update existing setting
            setting.value = data.value
            if data.description is not None:
                setting.description = data.description
            setting.updated_by = updated_by

        self.db.commit()
        self.db.refresh(setting)
        return setting
