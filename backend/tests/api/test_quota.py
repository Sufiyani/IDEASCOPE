"""
IdeaScope – Quota service tests.
Owner: Member 3 (Sarmad Arshad)

Tests for quota management and increment logic.
Now uses Postgres test DB from conftest.py (supports ARRAY types).
"""

from datetime import UTC, datetime, timedelta

from app.models.quota import Quota
from app.services.quota_service import get_quota_status, increment_quota, upsert_quota


def test_upsert_quota_create(db):
    """Test creating a new quota."""
    now = datetime.now(UTC)
    result = upsert_quota(
        db,
        entity_type="user",
        entity_id=1,
        period="monthly",
        limit_requests=100,
        limit_tokens=10000,
        period_start=now,
        period_end=now + timedelta(days=30),
    )

    assert result.entity_type == "user"
    assert result.entity_id == 1
    assert result.period == "monthly"
    assert result.limit_requests == 100
    assert result.limit_tokens == 10000
    assert result.used_requests == 0
    assert result.used_tokens == 0


def test_upsert_quota_update(db):
    """Test updating an existing quota."""
    now = datetime.now(UTC)
    # Create initial quota
    upsert_quota(
        db,
        entity_type="user",
        entity_id=1,
        period="monthly",
        limit_requests=100,
        limit_tokens=10000,
        period_start=now,
        period_end=now + timedelta(days=30),
    )

    # Update with higher limits
    result = upsert_quota(
        db,
        entity_type="user",
        entity_id=1,
        period="monthly",
        limit_requests=200,
        limit_tokens=20000,
        period_start=now,
        period_end=now + timedelta(days=30),
    )

    assert result.limit_requests == 200
    assert result.limit_tokens == 20000


def test_get_quota_status_exists(db):
    """Test getting quota status when quota exists."""
    now = datetime.now(UTC)
    upsert_quota(
        db,
        entity_type="group",
        entity_id=5,
        period="daily",
        limit_requests=50,
        limit_tokens=5000,
        period_start=now,
        period_end=now + timedelta(days=1),
    )

    status = get_quota_status(db, entity_type="group", entity_id=5)

    assert status["exists"] is True
    assert status["used_requests"] == 0
    assert status["used_tokens"] == 0
    assert status["limit_requests"] == 50
    assert status["limit_tokens"] == 5000


def test_get_quota_status_missing(db):
    """Test getting quota status when no quota configured."""
    status = get_quota_status(db, entity_type="user", entity_id=999)

    assert status["exists"] is False
    assert status["used_requests"] == 0
    assert status["used_tokens"] == 0
    assert status["limit_requests"] == 0
    assert status["limit_tokens"] == 0


def test_increment_quota_success(db):
    """Test incrementing quota when space available."""
    now = datetime.now(UTC)
    upsert_quota(
        db,
        entity_type="user",
        entity_id=10,
        period="weekly",
        limit_requests=100,
        limit_tokens=10000,
        period_start=now,
        period_end=now + timedelta(days=7),
    )

    result = increment_quota(db, entity_type="user", entity_id=10, requests=1, tokens=250)

    assert result is True

    # Verify increment
    quota = db.query(Quota).filter_by(entity_type="user", entity_id=10).first()
    assert quota.used_requests == 1
    assert quota.used_tokens == 250


def test_increment_quota_not_found(db):
    """Test incrementing when no quota configured."""
    result = increment_quota(db, entity_type="user", entity_id=999, requests=1, tokens=100)

    assert result is False


def test_increment_quota_multiple_times(db):
    """Test multiple increments accumulate correctly."""
    now = datetime.now(UTC)
    upsert_quota(
        db,
        entity_type="global",
        entity_id=None,
        period="monthly",
        limit_requests=1000,
        limit_tokens=100000,
        period_start=now,
        period_end=now + timedelta(days=30),
    )

    # Increment 3 times
    increment_quota(db, entity_type="global", entity_id=None, requests=10, tokens=1000)
    increment_quota(db, entity_type="global", entity_id=None, requests=5, tokens=500)
    increment_quota(db, entity_type="global", entity_id=None, requests=3, tokens=300)

    # Verify total
    quota = db.query(Quota).filter_by(entity_type="global", entity_id=None).first()
    assert quota.used_requests == 18
    assert quota.used_tokens == 1800
