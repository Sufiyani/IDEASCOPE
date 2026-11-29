"""
IdeaScope – Duplicate detection for past projects.
Owner: Member 3 (Sarmad Arshad)

Fuzzy duplicate detection based on title + abstract similarity.
Threshold is configurable via settings table.
"""

from __future__ import annotations

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.past_project import PastProject
from app.services.settings_service import get_setting_value

DEFAULT_SIMILARITY_THRESHOLD = 85  # 0-100 scale


def is_duplicate(db: Session, title: str, abstract: str) -> tuple[bool, int | None]:
    """
    Check if a past project with similar title+abstract already exists.

    Args:
        db: SQLAlchemy session.
        title: Project title.
        abstract: Project abstract.

    Returns:
        (is_duplicate, duplicate_id): If duplicate found, returns (True, project_id).
    """
    # Get threshold from settings
    threshold_str = get_setting_value(db, "dedupe_threshold", str(DEFAULT_SIMILARITY_THRESHOLD))
    try:
        threshold = int(threshold_str)
    except ValueError:
        threshold = DEFAULT_SIMILARITY_THRESHOLD

    # Query all existing projects
    stmt = select(PastProject.id, PastProject.raw_title, PastProject.raw_abstract)
    rows = db.execute(stmt).all()

    for row in rows:
        existing_id, existing_title, existing_abstract = row

        # Compute similarity scores
        title_sim = fuzz.ratio(title.lower(), existing_title.lower())
        abstract_sim = fuzz.partial_ratio(abstract.lower(), existing_abstract.lower())

        # Combined score (weighted average)
        combined = (title_sim * 0.6) + (abstract_sim * 0.4)

        if combined >= threshold:
            return True, existing_id

    return False, None


def find_potential_duplicates(
    db: Session, title: str, abstract: str, top_n: int = 5
) -> list[dict]:
    """
    Find top N most similar past projects (for admin review).

    Args:
        db: SQLAlchemy session.
        title: Project title.
        abstract: Project abstract.
        top_n: Number of top matches to return.

    Returns:
        List of dicts with {id, title, similarity_score}.
    """
    threshold_str = get_setting_value(db, "dedupe_threshold", str(DEFAULT_SIMILARITY_THRESHOLD))
    try:
        threshold = int(threshold_str) - 10  # Lower threshold for suggestions
    except ValueError:
        threshold = DEFAULT_SIMILARITY_THRESHOLD - 10

    stmt = select(PastProject.id, PastProject.raw_title, PastProject.raw_abstract)
    rows = db.execute(stmt).all()

    matches = []
    for row in rows:
        existing_id, existing_title, existing_abstract = row

        title_sim = fuzz.ratio(title.lower(), existing_title.lower())
        abstract_sim = fuzz.partial_ratio(abstract.lower(), existing_abstract.lower())
        combined = (title_sim * 0.6) + (abstract_sim * 0.4)

        if combined >= threshold:
            matches.append(
                {
                    "id": existing_id,
                    "title": existing_title,
                    "similarity_score": round(combined, 2),
                }
            )

    # Sort by similarity descending
    matches.sort(key=lambda x: x["similarity_score"], reverse=True)
    return matches[:top_n]
