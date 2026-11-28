"""
IdeaScope – Ingestion tests.
Owner: Member 3 (Sarmad Arshad)

Tests for text extraction, deduplication, and normalization.
"""

import tempfile
from pathlib import Path

import pytest
from docx import Document as DocxDocument
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ingestion.dedupe import find_potential_duplicates, is_duplicate
from app.ingestion.normalize import normalize_project_type, normalize_sdg_text
from app.ingestion.text_extract import TextExtractionError, extract_text_from_file
from app.models.base import Base
from app.models.past_project import PastProject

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


# ── Text Extraction Tests ─────────────────────────────────────────────────────


def test_extract_txt():
    """Test TXT file extraction."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("This is a test document.\nSecond line.")
        path = Path(f.name)

    try:
        text = extract_text_from_file(path)
        assert "This is a test document" in text
        assert "Second line" in text
    finally:
        path.unlink()


def test_extract_docx():
    """Test DOCX file extraction."""
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        path = Path(f.name)

    try:
        doc = DocxDocument()
        doc.add_paragraph("Test paragraph one.")
        doc.add_paragraph("Test paragraph two.")
        doc.save(path)

        text = extract_text_from_file(path)
        assert "Test paragraph one" in text
        assert "Test paragraph two" in text
    finally:
        path.unlink()


def test_extract_empty_file():
    """Test extraction from empty file (should raise error)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("")
        path = Path(f.name)

    try:
        with pytest.raises(TextExtractionError, match="No text content"):
            extract_text_from_file(path)
    finally:
        path.unlink()


def test_extract_nonexistent_file():
    """Test extraction from nonexistent file."""
    with pytest.raises(TextExtractionError, match="File not found"):
        extract_text_from_file("/nonexistent/file.txt")


def test_extract_unsupported_type():
    """Test extraction from unsupported file type."""
    with tempfile.NamedTemporaryFile(suffix=".xyz", delete=False) as f:
        path = Path(f.name)

    try:
        with pytest.raises(TextExtractionError, match="Unsupported file type"):
            extract_text_from_file(path)
    finally:
        path.unlink()


# ── Normalization Tests ───────────────────────────────────────────────────────


def test_normalize_sdg_explicit():
    """Test SDG extraction from explicit numbers."""
    text = "SDG 3, SDG 4, Goal 5"
    sdgs = normalize_sdg_text(text)
    assert 3 in sdgs
    assert 4 in sdgs
    assert 5 in sdgs


def test_normalize_sdg_keywords():
    """Test SDG extraction from keywords."""
    text = "This project addresses good health and clean water issues"
    sdgs = normalize_sdg_text(text)
    assert 3 in sdgs  # Good health
    assert 6 in sdgs  # Clean water


def test_normalize_sdg_mixed():
    """Test SDG extraction from mixed formats."""
    text = "SDG 1, zero hunger, SDG 13 climate action"
    sdgs = normalize_sdg_text(text)
    assert 1 in sdgs
    assert 2 in sdgs  # Zero hunger
    assert 13 in sdgs


def test_normalize_sdg_empty():
    """Test SDG extraction from empty text."""
    sdgs = normalize_sdg_text("")
    assert sdgs == []


def test_normalize_project_type():
    """Test project type normalization."""
    assert normalize_project_type("Web Application") == "web"
    assert normalize_project_type("Mobile App") == "mobile"
    assert normalize_project_type("Machine Learning") == "ml"
    assert normalize_project_type("Data Science") == "data"
    assert normalize_project_type("IoT System") == "iot"
    assert normalize_project_type("Unknown Type") == "other"
    assert normalize_project_type("") is None


# ── Deduplication Tests ───────────────────────────────────────────────────────


def test_is_duplicate_exact_match(db):
    """Test duplicate detection with exact match."""
    # Create existing project
    proj = PastProject(
        raw_title="Test Project Title",
        raw_abstract="This is a test abstract for duplicate detection.",
        year=2024,
    )
    db.add(proj)
    db.commit()

    # Check duplicate
    is_dup, dup_id = is_duplicate(
        db, "Test Project Title", "This is a test abstract for duplicate detection."
    )
    assert is_dup is True
    assert dup_id == proj.id


def test_is_duplicate_similar(db):
    """Test duplicate detection with similar text."""
    proj = PastProject(
        raw_title="Machine Learning for Healthcare",
        raw_abstract="A system that uses ML algorithms to predict diseases.",
        year=2024,
    )
    db.add(proj)
    db.commit()

    # Very similar
    is_dup, _ = is_duplicate(
        db,
        "Machine Learning for Health Care",  # slight variation
        "A system using ML algorithms to predict disease.",
    )
    assert is_dup is True


def test_is_duplicate_different(db):
    """Test duplicate detection with different projects."""
    proj = PastProject(
        raw_title="E-commerce Website",
        raw_abstract="An online shopping platform with payment gateway.",
        year=2024,
    )
    db.add(proj)
    db.commit()

    # Completely different
    is_dup, _ = is_duplicate(
        db,
        "Mobile Game Development",
        "A 2D platformer game built with Unity engine.",
    )
    assert is_dup is False


def test_find_potential_duplicates(db):
    """Test finding top N potential duplicates."""
    # Create multiple projects
    projects = [
        ("Web App for Education", "Online learning platform"),
        ("Education Management System", "School management software"),
        ("Healthcare Monitoring", "Patient monitoring system"),
    ]
    for title, abstract in projects:
        db.add(PastProject(raw_title=title, raw_abstract=abstract, year=2024))
    db.commit()

    # Find matches for similar project
    matches = find_potential_duplicates(db, "Educational Web Application", "E-learning platform", top_n=2)

    assert len(matches) <= 2
    if matches:
        assert "similarity_score" in matches[0]
        assert "title" in matches[0]
