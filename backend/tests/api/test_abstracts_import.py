"""
Tests for abstracts/past projects, especially Excel import.
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from app.models.import_batch import ImportBatch


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def sample_excel_file() -> Path:
    """Create a small sample Excel file for testing."""
    try:
        import openpyxl
    except ImportError:
        pytest.skip("openpyxl not installed")

    # Create a workbook with sample data
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Projects"

    # Header row
    ws["A1"] = "ID"
    ws["B1"] = "Project Title"
    ws["C1"] = "Project Category"
    ws["D1"] = "Project Related to SDG"
    ws["E1"] = "Project Abstract"

    # Sample data rows
    ws["A2"] = 1
    ws["B2"] = "Web App for Health"
    ws["C2"] = "web"
    ws["D2"] = "SDG 3"
    ws["E2"] = "A platform for managing health records and appointments online."

    ws["A3"] = 2
    ws["B3"] = "ML for Crop Prediction"
    ws["C3"] = "ml"
    ws["D3"] = "SDG 2"
    ws["E3"] = "Machine learning system to predict crop yields based on weather and soil data."

    ws["A4"] = 3
    ws["B4"] = "IoT Water Quality Monitor"
    ws["C4"] = "iot"
    ws["D4"] = "SDG 6"
    ws["E4"] = "IoT sensors and dashboard for real-time water quality monitoring in rivers."

    # Save to temp file
    temp_dir = Path(tempfile.gettempdir()) / "ideascope_test_imports"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_file = temp_dir / "sample_import.xlsx"
    wb.save(temp_file)

    yield temp_file

    # Cleanup
    if temp_file.exists():
        temp_file.unlink()


def test_import_excel_admin_only(client, sample_excel_file, student_token):
    """Test that import endpoint requires admin role."""
    with open(sample_excel_file, "rb") as f:
        r = client.post(
            "/abstracts/import",
            files={
                "file": (
                    "sample.xlsx",
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            data={"batch": "2024F"},
            headers=_auth(student_token),
        )

    # Student should get 403 Forbidden
    assert r.status_code == 403


def test_import_excel_requires_batch_field(client, sample_excel_file, admin_token):
    """Test that batch field is required."""
    with open(sample_excel_file, "rb") as f:
        r = client.post(
            "/abstracts/import",
            files={
                "file": (
                    "sample.xlsx",
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            headers=_auth(admin_token),
        )

    # Should fail without batch field
    assert r.status_code in [400, 422]


def test_import_excel_success(client, db, sample_excel_file, admin_token):
    """Test successful Excel import."""
    with open(sample_excel_file, "rb") as f:
        r = client.post(
            "/abstracts/import",
            files={
                "file": (
                    "sample.xlsx",
                    f,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
            data={"batch": "2024F"},
            headers=_auth(admin_token),
        )

    # Should return 202 ACCEPTED
    assert r.status_code == 202

    # Response should contain batch info
    data = r.json()
    assert "id" in data
    assert data["batch"] == "2024F"
    assert data["status"] == "queued"

    # ImportBatch should be created in DB
    batch_id = data["id"]
    batch = db.get(ImportBatch, batch_id)
    assert batch is not None
    assert batch.batch == "2024F"
    assert batch.status == "queued"
    assert batch.total_rows == 0  # Will be updated by worker


def test_import_excel_invalid_format(client, admin_token):
    """Test that invalid file formats are rejected."""
    with tempfile.NamedTemporaryFile(suffix=".txt", mode="w") as f:
        f.write("Not an Excel file")
        f.flush()

        with open(f.name, "rb") as file_obj:
            r = client.post(
                "/abstracts/import",
                files={"file": ("test.txt", file_obj, "text/plain")},
                data={"batch": "2024F"},
                headers=_auth(admin_token),
            )

    # Should reject non-Excel formats
    assert r.status_code == 400


def test_get_import_batch_status(client, db, admin_token):
    """Test getting import batch status."""
    # Create an import batch
    from app.models.user import User

    admin = db.query(User).filter(User.role == "admin").first()
    batch = ImportBatch(
        file_name="test.xlsx",
        batch="2024S",
        uploaded_by=admin.id,
        status="completed",
        total_rows=5,
        created_count=3,
        duplicate_count=1,
        failed_count=1,
    )
    db.add(batch)
    db.commit()

    # Get batch status
    r = client.get(f"/abstracts/import/{batch.id}", headers=_auth(admin_token))

    assert r.status_code == 200
    data = r.json()
    assert data["id"] == batch.id
    assert data["batch"] == "2024S"
    assert data["status"] == "completed"
    assert data["total_rows"] == 5
    assert data["created_count"] == 3
    assert data["duplicate_count"] == 1
    assert data["failed_count"] == 1


def test_get_import_batch_not_found(client, admin_token):
    """Test getting non-existent batch."""
    r = client.get("/abstracts/import/99999", headers=_auth(admin_token))
    assert r.status_code == 404


def test_import_file_name_cannot_leave_the_upload_folder(
    client, db, sample_excel_file, admin_token, tmp_path, monkeypatch
):
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    data = sample_excel_file.read_bytes()
    r = client.post(
        "/abstracts/import",
        files={"file": ("../../../evil.xlsx", data)},
        data={"batch": "2024F"},
        headers=_auth(admin_token),
    )
    assert r.status_code == 202, r.text
    stored = Path(db.get(ImportBatch, r.json()["id"]).file_name)
    assert stored.parent == tmp_path / "imports" and stored.name.startswith("2024F_")
    assert stored.suffix == ".xlsx" and "evil" not in stored.name

    for label in ("../../x", "2024F/../a", "", "a" * 30):
        r = client.post(
            "/abstracts/import",
            files={"file": ("ok.xlsx", data)},
            data={"batch": label},
            headers=_auth(admin_token),
        )
        assert r.status_code == 422, label
