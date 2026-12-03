"""
IdeaScope – Abstracts service (past FYP projects).
Owner: Member 3 (Sarmad Arshad)
"""

from __future__ import annotations

import hashlib

from sqlalchemy.orm import Session

from app.models.import_batch import ImportBatch
from app.models.past_project import PastProject
from app.schemas.abstracts import PastProjectCreate, PastProjectUpdate


class AbstractService:
    """Service for managing past project abstracts."""

    def __init__(self, db: Session):
        self.db = db

    def create_past_project(self, data: PastProjectCreate, created_by: int) -> PastProject:
        """Create a new past project."""
        # Generate content hash for deduplication
        content_hash = hashlib.md5(f"{data.title}|{data.abstract}".encode()).hexdigest()

        project = PastProject(
            title=data.title,
            abstract=data.abstract,
            batch=data.batch,
            supervisor=data.supervisor,
            primary_category_id=data.primary_category_id,
            secondary_category_id=data.secondary_category_id,
            project_type=data.project_type,
            sdg_raw=data.sdg_raw,
            content_hash=content_hash,
            abstract_words=len(data.abstract.split()),
            status="pending",
        )
        self.db.add(project)
        self.db.commit()
        self.db.refresh(project)
        return project

    def list_past_projects(
        self,
        skip: int = 0,
        limit: int = 100,
        batch: str | None = None,
        status_filter: str | None = None,
        needs_review: bool | None = None,
        q: str | None = None,
    ) -> list[PastProject]:
        """List past projects with filters (q: words in the title or the abstract)."""
        query = self.db.query(PastProject)
        if q:
            like = f"%{q.strip()}%"
            query = query.filter(PastProject.title.ilike(like) | PastProject.abstract.ilike(like))
        if needs_review is not None:
            query = query.filter(PastProject.needs_review.is_(needs_review))

        if batch:
            query = query.filter(PastProject.batch == batch)
        if status_filter:
            query = query.filter(PastProject.status == status_filter)

        return (
            query.order_by(PastProject.batch.desc(), PastProject.id).offset(skip).limit(limit).all()
        )

    def get_past_project(self, project_id: int) -> PastProject | None:
        """Get a past project by ID."""
        return self.db.query(PastProject).filter(PastProject.id == project_id).first()

    def update_past_project(self, project_id: int, data: PastProjectUpdate) -> PastProject | None:
        """Update a past project."""
        project = self.get_past_project(project_id)
        if not project:
            return None

        update_data = data.model_dump(exclude_unset=True)

        # Recompute content_hash if title or abstract changed
        if "title" in update_data or "abstract" in update_data:
            new_title = update_data.get("title", project.title)
            new_abstract = update_data.get("abstract", project.abstract)
            update_data["content_hash"] = hashlib.md5(
                f"{new_title}|{new_abstract}".encode()
            ).hexdigest()

        # Recompute abstract_words if abstract changed
        if "abstract" in update_data:
            update_data["abstract_words"] = len(update_data["abstract"].split())

        for key, value in update_data.items():
            setattr(project, key, value)

        self.db.commit()
        self.db.refresh(project)
        return project

    def delete_past_project(self, project_id: int) -> bool:
        """Delete a past project."""
        project = self.get_past_project(project_id)
        if not project:
            return False

        self.db.delete(project)
        self.db.commit()
        return True

    def reprocess_past_project(self, project_id: int) -> PastProject | None:
        """Reprocess a past project (mark for re-extraction/analysis)."""
        project = self.get_past_project(project_id)
        if not project:
            return None

        project.status = "pending"
        project.needs_review = False
        self.db.commit()
        self.db.refresh(project)
        return project

    def process_job_running(self, project_id: int) -> bool:
        """True when a process_abstract job for this project is queued or running."""
        from app.models.job import Job

        return (
            self.db.query(Job.id)
            .filter(
                Job.type == "process_abstract",
                Job.target_id == project_id,
                Job.status.in_(("queued", "running")),
            )
            .first()
            is not None
        )

    # ── whole batches (admin past-projects page) ─────────────────────────────

    def list_batches(self) -> list[dict]:
        """Every batch with counts: total, processed, still processing, failed, review, hidden."""
        from sqlalchemy import case, func

        def count_if(condition):
            return func.sum(case((condition, 1), else_=0))

        rows = (
            self.db.query(
                PastProject.batch,
                func.count(PastProject.id),
                count_if(PastProject.status == "completed"),
                count_if(PastProject.status.in_(("pending", "processing"))),
                count_if(PastProject.status.in_(("review_required", "failed"))),
                count_if(PastProject.needs_review.is_(True)),
                count_if(PastProject.hidden.is_(True)),
            )
            .group_by(PastProject.batch)
            .order_by(PastProject.batch.desc())
            .all()
        )
        keys = ("batch", "total", "completed", "in_progress", "failed", "needs_review", "hidden")
        return [dict(zip(keys, (r[0], *(int(v or 0) for v in r[1:])), strict=True)) for r in rows]

    def set_batch_hidden(self, batch: str, hidden: bool) -> int:
        """Hide (or show again) every project of a batch in the AI comparison."""
        count = (
            self.db.query(PastProject)
            .filter(PastProject.batch == batch)
            .update({PastProject.hidden: hidden}, synchronize_session=False)
        )
        self.db.commit()
        return count

    def delete_batch(self, batch: str) -> int:
        """Delete every project of a batch (features and SDG links go with them)."""
        projects = self.db.query(PastProject).filter(PastProject.batch == batch).all()
        for project in projects:
            self.db.delete(project)
        self.db.commit()
        return len(projects)

    def get_import_batch(self, batch_id: int) -> ImportBatch | None:
        """Get import batch by ID."""
        return self.db.query(ImportBatch).filter(ImportBatch.id == batch_id).first()
