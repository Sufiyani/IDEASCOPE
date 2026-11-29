"""
IdeaScope – Quota model tests.
Owner: Member 3 (Sarmad Arshad)

Tests for quota management with the redesigned schema.
Now uses acceptance limits per category/SDG per year.
"""

from app.services.quota_service import QuotaService


def test_create_quota_category(db):
    """Test creating a category quota."""
    service = QuotaService(db)
    result = service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 20,
            },
        )()
    )

    assert result.year == 2025
    assert result.kind == "category"
    assert result.category_id == 1
    assert result.sdg_number is None
    assert result.max_count == 20


def test_create_quota_sdg(db):
    """Test creating an SDG quota."""
    service = QuotaService(db)
    result = service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "sdg",
                "category_id": None,
                "sdg_number": 3,
                "max_count": 10,
            },
        )()
    )

    assert result.year == 2025
    assert result.kind == "sdg"
    assert result.category_id is None
    assert result.sdg_number == 3
    assert result.max_count == 10


def test_list_quotas_all(db):
    """Test listing all quotas."""
    service = QuotaService(db)
    # Create a few quotas
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 15,
            },
        )()
    )
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "sdg",
                "category_id": None,
                "sdg_number": 1,
                "max_count": 12,
            },
        )()
    )

    quotas = service.list_quotas()
    assert len(quotas) >= 2


def test_list_quotas_by_year(db):
    """Test filtering quotas by year."""
    service = QuotaService(db)
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2024,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 15,
            },
        )()
    )
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 20,
            },
        )()
    )

    quotas_2024 = service.list_quotas(year=2024)
    quotas_2025 = service.list_quotas(year=2025)

    assert len(quotas_2024) >= 1
    assert len(quotas_2025) >= 1
    assert all(q.year == 2024 for q in quotas_2024)
    assert all(q.year == 2025 for q in quotas_2025)


def test_list_quotas_by_kind(db):
    """Test filtering quotas by kind."""
    service = QuotaService(db)
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 15,
            },
        )()
    )

    quotas_category = service.list_quotas(kind="category")
    assert all(q.kind == "category" for q in quotas_category)


def test_get_quota(db):
    """Test retrieving a quota by ID."""
    service = QuotaService(db)
    created = service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 2,
                "sdg_number": None,
                "max_count": 25,
            },
        )()
    )

    retrieved = service.get_quota(created.id)
    assert retrieved is not None
    assert retrieved.year == 2025
    assert retrieved.category_id == 2


def test_update_quota(db):
    """Test updating a quota."""
    service = QuotaService(db)
    created = service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 1,
                "sdg_number": None,
                "max_count": 15,
            },
        )()
    )

    # Update max_count
    update_obj = type(
        "QuotaUpdate", (), {"max_count": 25, "model_dump": lambda self, **kw: {"max_count": 25}}
    )()
    updated = service.update_quota(created.id, update_obj)

    assert updated is not None
    assert updated.max_count == 25


def test_get_category_quota(db):
    """Test retrieving quota for a specific category."""
    service = QuotaService(db)
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "category",
                "category_id": 3,
                "sdg_number": None,
                "max_count": 18,
            },
        )()
    )

    quota = service.get_category_quota(2025, 3)
    assert quota is not None
    assert quota.category_id == 3
    assert quota.max_count == 18


def test_get_sdg_quota(db):
    """Test retrieving quota for a specific SDG."""
    service = QuotaService(db)
    service.create_quota(
        type(
            "QuotaCreate",
            (),
            {
                "year": 2025,
                "kind": "sdg",
                "category_id": None,
                "sdg_number": 5,
                "max_count": 12,
            },
        )()
    )

    quota = service.get_sdg_quota(2025, 5)
    assert quota is not None
    assert quota.sdg_number == 5
    assert quota.max_count == 12
