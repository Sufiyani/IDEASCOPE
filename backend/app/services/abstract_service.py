"""
IdeaScope – Past project (abstracts) service.
Owner: Member 3 (Sarmad Arshad)

Business logic for past project CRUD and job queuing.
"""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.audit import write_audit
from app.models.past_project import PastProject, PastProjectSDG
from app.schemas.abstracts import (
    PastProjectCreate,
    PastProjectListItem,
    PastProjectListResponse,
    PastProjectResponse,
    PastProjectUpdate,
)
from app.worker.queue import enqueue_job


def create_past_project(
    db: Session, data: PastProjectCreate, import_batch_id: int | None, actor_id: int | None
) -> PastProjectResponse:
    """
    Admin manually creates one past project.
    Queues a 'process_abstract' job for AI extraction.
    """
    proj = PastProject(
        import_batch_id=import_batch_id,
        raw_title=data.raw_title,
        raw_abstract=data.raw_abstract,
        year=data.year,
        category_id=data.category_id,
    )
    db.add(proj)
    db.flush()

    # Add SDGs
    if data.sdg_numbers:
        for num in data.sdg_numbers:
            db.add(PastProjectSDG(past_project_id=proj.id, sdg_number=num))
        db.flush()

    # Queue AI processing job
    enqueue_job(db, "process_abstract", target_id=proj.id, created_by=actor_id)

    # Audit log
    write_audit(
        db,
        actor_id=actor_id,
        action="past_project.created",
        target_type="PastProject",
        target_id=proj.id,
        details={"year": data.year, "title": data.raw_title},
    )

    return _build_response(db, proj)


def get_past_project(db: Session, project_id: int) -> PastProjectResponse:
    """Retrieve one past project by ID."""
    proj = db.get(PastProject, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="past_project_not_found")
    return _build_response(db, proj)


def list_past_projects(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    year: int | None = None,
    category_id: int | None = None,
    search: str | None = None,
) -> PastProjectListResponse:
    """
    Paginated list of past projects with filters.
    """
    stmt = select(PastProject)

    # Filters
    if year is not None:
        stmt = stmt.where(PastProject.year == year)
    if category_id is not None:
        stmt = stmt.where(PastProject.category_id == category_id)
    if search:
        search_pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                PastProject.raw_title.ilike(search_pattern),
                PastProject.raw_abstract.ilike(search_pattern),
            )
        )

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    # Paginate
    stmt = stmt.order_by(PastProject.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    rows = db.scalars(stmt).all()

    items = [PastProjectListItem.model_validate(r) for r in rows]
    return PastProjectListResponse(items=items, total=total, page=page, page_size=page_size)


def update_past_project(
    db: Session, project_id: int, data: PastProjectUpdate, actor_id: int | None
) -> PastProjectResponse:
    """
    Admin updates past project metadata (not AI fields).
    """
    proj = db.get(PastProject, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="past_project_not_found")

    old_values = {
        "title": proj.raw_title,
        "abstract": proj.raw_abstract[:100],
        "year": proj.year,
        "category_id": proj.category_id,
    }

    # Update fields
    if data.raw_title is not None:
        proj.raw_title = data.raw_title
    if data.raw_abstract is not None:
        proj.raw_abstract = data.raw_abstract
    if data.year is not None:
        proj.year = data.year
    if data.category_id is not None:
        proj.category_id = data.category_id

    # Update SDGs
    if data.sdg_numbers is not None:
        # Delete existing
        db.execute(delete(PastProjectSDG).where(PastProjectSDG.past_project_id == project_id))
        # Add new
        for num in data.sdg_numbers:
            db.add(PastProjectSDG(past_project_id=project_id, sdg_number=num))

    db.flush()

    # Audit log
    write_audit(
        db,
        actor_id=actor_id,
        action="past_project.updated",
        target_type="PastProject",
        target_id=project_id,
        details={"old": old_values, "new": {"title": proj.raw_title}},
    )

    return _build_response(db, proj)


def delete_past_project(db: Session, project_id: int, actor_id: int | None) -> None:
    """
    Admin deletes a past project.
    """
    proj = db.get(PastProject, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="past_project_not_found")

    write_audit(
        db,
        actor_id=actor_id,
        action="past_project.deleted",
        target_type="PastProject",
        target_id=project_id,
        details={"title": proj.raw_title},
    )

    db.delete(proj)
    db.flush()


def reprocess_past_project(db: Session, project_id: int, actor_id: int | None) -> None:
    """
    Admin triggers AI reprocessing by enqueueing a new job.
    """
    proj = db.get(PastProject, project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="past_project_not_found")

    enqueue_job(db, "process_abstract", target_id=proj.id, created_by=actor_id)

    write_audit(
        db,
        actor_id=actor_id,
        action="past_project.reprocess",
        target_type="PastProject",
        target_id=project_id,
    )


def _build_response(db: Session, proj: PastProject) -> PastProjectResponse:
    """Helper: build response with SDGs."""
    stmt = select(PastProjectSDG.sdg_number).where(PastProjectSDG.past_project_id == proj.id)
    sdg_numbers = list(db.scalars(stmt).all())

    return PastProjectResponse(
        id=proj.id,
        raw_title=proj.raw_title,
        raw_abstract=proj.raw_abstract,
        year=proj.year,
        category_id=proj.category_id,
        sdg_numbers=sdg_numbers,
        import_batch_id=proj.import_batch_id,
        created_at=proj.created_at,
        updated_at=proj.updated_at,
    )
