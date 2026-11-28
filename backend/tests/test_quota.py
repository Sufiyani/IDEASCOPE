"""
IdeaScope – Quota service tests.
Owner: Member 3 (Sarmad Arshad)

Tests for quota management and increment logic.
"""

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.category import Category
from app.models.quota import Quota
from app.services.quota_service import get_quota_status, increment_quota, upsert_quota

# Test database
TEST_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DATABASE_URL)
TestSessionLocal = sessionmaker(bind=engine)


@pytest.fixture
def db():
    """Create test database session."""
    Base.metadata.create_all(bind=engine)
    session = TestSessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_category(db):
    """Create a test category."""
    cat = Category(id=1, name="Test Category")
    db.add(cat)
    db.commit()
    return cat


def test_upsert_quota_create(db, test_category):
    """Test creating a new quota."""
    result = upsert_quota(db, year=2024, category_id=1, max_projects=10)
    db.commit()

    assert result.year == 2024
    assert result.category_id == 1
    assert result.max_projects == 10
    assert result.used == 0
    assert result.available == 10


def test_upsert_quota_update(db, test_category):
    """Test updating an existing quota."""
    # Create initial quota
    upsert_quota(db, year=2024, category_id=1, max_projects=10)
    db.commit()

    # Update
    result = upsert_quota(db, year=2024, category_id=1, max_projects=15)
    db.commit()

    assert result.max_projects == 15
    assert result.available == 15


def test_get_quota_status_exists(db, test_category):
    """Test getting quota status when quota exists."""
    upsert_quota(db, year=2024, category_id=1, max_projects=10)
    db.commit()

    status = get_quota_status(db, year=2024, category_id=1)

    assert status.year == 2024
    assert status.category_id == 1
    assert status.max_projects == 10
    assert status.used == 0
    assert status.available == 10
    assert status.is_full is False


def test_get_quota_status_missing(db, test_category):
    """Test getting quota status when no quota configured (should return full)."""
    status = get_quota_status(db, year=2024, category_id=1)

    assert status.year == 2024
    assert status.category_id == 1
    assert status.max_projects == 0
    assert status.used == 0
    assert status.available == 0
    assert status.is_full is True


def test_increment_quota_success(db, test_category):
    """Test incrementing quota when space available."""
    upsert_quota(db, year=2024, category_id=1, max_projects=10)
    db.commit()

    increment_quota(db, year=2024, category_id=1)
    db.commit()

    # Verify increment
    quota = db.query(Quota).filter_by(year=2024, category_id=1).first()
    assert quota.used == 1


def test_increment_quota_full(db, test_category):
    """Test incrementing quota when full (should raise error)."""
    # Create quota with used = max
    quota = Quota(year=2024, category_id=1, max_projects=5, used=5)
    db.add(quota)
    db.commit()

    with pytest.raises(HTTPException) as exc_info:
        increment_quota(db, year=2024, category_id=1)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "quota_full"


def test_increment_quota_not_configured(db, test_category):
    """Test incrementing when no quota configured."""
    with pytest.raises(HTTPException) as exc_info:
        increment_quota(db, year=2024, category_id=1)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "quota_not_configured"


def test_quota_status_full_flag(db, test_category):
    """Test is_full flag calculation."""
    # Not full
    upsert_quota(db, year=2024, category_id=1, max_projects=10)
    db.commit()
    status = get_quota_status(db, year=2024, category_id=1)
    assert status.is_full is False

    # Exactly full
    quota = db.query(Quota).filter_by(year=2024, category_id=1).first()
    quota.used = 10
    db.commit()
    status = get_quota_status(db, year=2024, category_id=1)
    assert status.is_full is True

    # Over full (edge case)
    quota.used = 11
    db.commit()
    status = get_quota_status(db, year=2024, category_id=1)
    assert status.is_full is True
