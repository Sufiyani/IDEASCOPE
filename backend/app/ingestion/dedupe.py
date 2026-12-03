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


def _threshold(db: Session) -> int:
    try:
        return int(get_setting_value(db, "dedupe_threshold", str(DEFAULT_SIMILARITY_THRESHOLD)))
    except (TypeError, ValueError):
        return DEFAULT_SIMILARITY_THRESHOLD


def _similarity(title: str, abstract: str, other_title: str, other_abstract: str) -> float:
    title_sim = fuzz.ratio(title.lower(), other_title.lower())
    abstract_sim = fuzz.partial_ratio(abstract.lower(), other_abstract.lower())
    return (title_sim * 0.6) + (abstract_sim * 0.4)


def is_duplicate(
    db: Session, title: str, abstract: str, batch: str | None = None
) -> tuple[bool, int | None]:
    """
    True when the SAME project is already in this batch (for example several group
    members submitted the same form). Only rows of the same batch are compared:
    a similar project from another year is a different project built again, and
    must stay in the knowledge base (see find_earlier_project).

    batch=None compares with every project (kept for old callers and tests).
    """
    threshold = _threshold(db)
    stmt = select(PastProject.id, PastProject.title, PastProject.abstract)
    if batch is not None:
        stmt = stmt.where(PastProject.batch == batch)
    for existing_id, existing_title, existing_abstract in db.execute(stmt).all():
        if _similarity(title, abstract, existing_title, existing_abstract) >= threshold:
            return True, existing_id
    return False, None


def find_earlier_project(
    db: Session, title: str, abstract: str, batch: str
) -> tuple[int, str, float] | None:
    """The most similar project from ANOTHER batch, if it passes the duplicate threshold.

    Returns (project id, its batch, score). The import keeps the new project and marks
    it for admin review ("looks like project #id of batch X"), so students see that the
    idea was built in more than one year, and the admin can spot a file uploaded twice.
    """
    threshold = _threshold(db)
    best = None
    stmt = select(PastProject.id, PastProject.batch, PastProject.title, PastProject.abstract).where(
        PastProject.batch != batch
    )
    for existing_id, existing_batch, existing_title, existing_abstract in db.execute(stmt).all():
        score = _similarity(title, abstract, existing_title, existing_abstract)
        if score >= threshold and (best is None or score > best[2]):
            best = (existing_id, existing_batch, round(score, 1))
    return best


def find_potential_duplicates(db: Session, title: str, abstract: str, top_n: int = 5) -> list[dict]:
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

    stmt = select(PastProject.id, PastProject.title, PastProject.abstract)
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
