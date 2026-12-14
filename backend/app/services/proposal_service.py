"""
IdeaScope – Proposals service.
Owner: Member 3 (Sarmad Arshad); authorization, idea upload and Final Scope by Member 1.

Rules:
- Students act only on their own group's proposals; admins read every proposal but
  never edit a student's idea or confirm its scope (the committee decision is separate).
- The status is changed only by the workflow (analyze, Final Scope, generation,
  committee decision), never by a PATCH.
"""

from __future__ import annotations

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import JOB_TYPE_ANALYZE_PROPOSAL, ROLE_ADMIN
from app.models.category import Category
from app.models.document import Document
from app.models.final_scope import FinalScope
from app.models.group import GroupMember
from app.models.job import Job
from app.models.proposal import Proposal
from app.models.sdg import SDG
from app.models.setting import Setting
from app.schemas.proposals import FinalScopeCreate, ProposalCreate, ProposalUpdate

# the student may change the idea (text, form, file) in these statuses
IDEA_EDITABLE = ("draft", "analyzed", "major_revision")
# the analysis may be started from these
ANALYZABLE = ("draft", "analyzed", "major_revision")
# the Final Scope may be confirmed or changed from these
SCOPE_EDITABLE = ("analyzed", "scope_confirmed", "generated", "major_revision")
# a group may start a new proposal only when its latest one ended like this
CLOSED_STATUSES = ("disapproved",)

IDEA_FORMATS = {".pdf": "pdf", ".docx": "docx", ".txt": "txt"}
# An uploaded report is read whole by the AI. About 120 pages of text; longer files are
# refused with a clear message instead of being cut without anyone noticing.
REPORT_MAX_CHARS = 400_000
# Fewer words than this means the file has no real text, e.g. a scanned PDF (only images)
REPORT_MIN_WORDS = 20


def _has_form_text(form_data: dict | None) -> bool:
    """True when the form describes the idea (not only category, SDGs or supervisors)."""
    form_data = form_data or {}
    return any(
        str(form_data.get(key) or "").strip(" []")
        for key in ("description", "problem", "users", "features", "tools")
    )


def academic_year(db: Session) -> int:
    """FYP year used for new proposals and quotas: setting 'academic_year', else this year."""
    setting = db.scalar(select(Setting).where(Setting.key == "academic_year"))
    try:
        return int(setting.value)
    except (AttributeError, TypeError, ValueError):
        return datetime.now(UTC).year


def own_group_id(db: Session, user) -> int | None:
    return db.scalar(select(GroupMember.group_id).where(GroupMember.user_id == user.id))


def _is_member(db: Session, group_id: int, user) -> bool:
    return (
        db.scalar(
            select(GroupMember.user_id).where(
                GroupMember.group_id == group_id, GroupMember.user_id == user.id
            )
        )
        is not None
    )


def _safe_name(name: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name).strip("._") or "idea"
    return stem[:120]


class ProposalService:
    """Service for managing proposals."""

    def __init__(self, db: Session):
        self.db = db

    # ── access ───────────────────────────────────────────────────────────────

    def get_for(self, proposal_id: int, user) -> Proposal:
        """The proposal if the user may see it: admins, or members of its group."""
        proposal = self.db.get(Proposal, proposal_id)
        if proposal is None:
            raise HTTPException(status_code=404, detail="proposal_not_found")
        if user.role != ROLE_ADMIN and not _is_member(self.db, proposal.group_id, user):
            # do not reveal that another group's proposal exists
            raise HTTPException(status_code=404, detail="proposal_not_found")
        return proposal

    def get_for_member(self, proposal_id: int, user) -> Proposal:
        """The proposal if the user is a member of its group (admins may only read)."""
        proposal = self.get_for(proposal_id, user)
        if user.role == ROLE_ADMIN:
            raise HTTPException(status_code=403, detail="only_group_members")
        return proposal

    # ── proposals ────────────────────────────────────────────────────────────

    def create_proposal(self, data: ProposalCreate, user) -> Proposal:
        if user.role == ROLE_ADMIN:
            raise HTTPException(status_code=403, detail="only_students_create_proposals")
        group_id = own_group_id(self.db, user)
        if group_id is None:
            raise HTTPException(status_code=409, detail="no_group")
        if data.group_id is not None and data.group_id != group_id:
            raise HTTPException(status_code=403, detail="not_your_group")
        latest = self.db.scalar(
            select(Proposal).where(Proposal.group_id == group_id).order_by(Proposal.id.desc())
        )
        if latest is not None and latest.status not in CLOSED_STATUSES:
            raise HTTPException(status_code=409, detail="proposal_exists")

        proposal = Proposal(
            group_id=group_id,
            year=academic_year(self.db),
            title=data.title.strip(),
            project_type=data.project_type,
            form_data=data.form_data,
            idea_text=(data.idea_text or "").strip() or None,
            status="draft",
            created_by=user.id,
        )
        self.db.add(proposal)
        self.db.commit()
        self.db.refresh(proposal)
        return proposal

    def list_proposals(
        self,
        user,
        skip: int = 0,
        limit: int = 100,
        group_id: int | None = None,
        year: int | None = None,
        status: str | None = None,
    ) -> list[Proposal]:
        """Admins: every proposal (with filters). Students: only their own group's."""
        query = select(Proposal)
        if user.role != ROLE_ADMIN:
            own = own_group_id(self.db, user)
            if own is None or (group_id is not None and group_id != own):
                return []
            group_id = own
        if group_id is not None:
            query = query.where(Proposal.group_id == group_id)
        if year is not None:
            query = query.where(Proposal.year == year)
        if status:
            query = query.where(Proposal.status == status)
        query = query.order_by(Proposal.id.desc()).offset(skip).limit(min(limit, 200))
        return list(self.db.scalars(query))

    def update_proposal(self, proposal_id: int, data: ProposalUpdate, user) -> Proposal:
        proposal = self.get_for_member(proposal_id, user)
        if proposal.status not in IDEA_EDITABLE:
            raise HTTPException(status_code=409, detail="proposal_locked")
        changes = data.model_dump(exclude_unset=True)
        if "title" in changes and changes["title"] is None:
            raise HTTPException(status_code=422, detail="title_required")
        if "form_data" in changes and changes["form_data"] is None:
            changes["form_data"] = {}
        if "idea_text" in changes:
            changes["idea_text"] = (changes["idea_text"] or "").strip() or None
        for key, value in changes.items():
            setattr(proposal, key, value)
        if changes and proposal.status == "analyzed":
            proposal.status = "draft"  # the report no longer matches the idea: analyse again
        self.db.commit()
        self.db.refresh(proposal)
        return proposal

    def trigger_analysis(self, proposal_id: int, user) -> Proposal:
        from app.worker.queue import enqueue_job

        proposal = self.get_for_member(proposal_id, user)
        running = self.db.scalar(
            select(Job.id).where(
                Job.type == JOB_TYPE_ANALYZE_PROPOSAL,
                Job.target_id == proposal.id,
                Job.status.in_(("queued", "running")),
            )
        )
        if running is not None or proposal.status == "analyzing":
            raise HTTPException(status_code=409, detail="analysis_running")
        if proposal.status not in ANALYZABLE:
            raise HTTPException(status_code=409, detail="proposal_locked")
        if proposal.input_mode == "upload":
            if not (proposal.report_text or "").strip():
                raise HTTPException(status_code=409, detail="report_missing")
        elif not (proposal.idea_text or "").strip() and not _has_form_text(proposal.form_data):
            raise HTTPException(status_code=409, detail="idea_missing")

        proposal.status = "analyzing"
        enqueue_job(self.db, JOB_TYPE_ANALYZE_PROPOSAL, proposal.id, created_by=user.id)
        self.db.commit()
        self.db.refresh(proposal)
        return proposal

    # ── idea file ────────────────────────────────────────────────────────────

    def upload_idea_file(
        self, proposal_id: int, file_name: str, content: bytes, user, upload_dir: Path, max_mb: int
    ) -> tuple[Document, int, str]:
        """Save an idea file (PDF/DOCX/TXT) and keep its whole text as the report to analyse.

        Uploading switches the proposal to 'upload' mode. No form field is filled: the form
        is the other way to give the idea and stays as the students left it."""
        from app.ingestion.text_extract import TextExtractionError, extract_text_from_file

        proposal = self.get_for_member(proposal_id, user)
        if proposal.status not in IDEA_EDITABLE:
            raise HTTPException(status_code=409, detail="proposal_locked")
        ext = Path(file_name or "").suffix.lower()
        if ext not in IDEA_FORMATS:
            raise HTTPException(status_code=415, detail="unsupported_file_type")
        if not content:
            raise HTTPException(status_code=422, detail="empty_file")
        if len(content) > max_mb * 1024 * 1024:
            raise HTTPException(status_code=413, detail="file_too_large")

        version = (
            self.db.scalar(
                select(func.max(Document.version)).where(
                    Document.proposal_id == proposal.id, Document.type == "idea_file"
                )
            )
            or 0
        ) + 1
        folder = upload_dir / "ideas" / str(proposal.id) / f"v{version}"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / _safe_name(file_name)
        if path.suffix.lower() != ext:
            path = path.with_suffix(ext)
        path.write_bytes(content)
        try:
            text = extract_text_from_file(path)
        except TextExtractionError as error:
            shutil.rmtree(folder, ignore_errors=True)
            # no library messages or server paths to the client
            empty = "No text content" in str(error)
            detail = "no_text_found" if empty else "text_extraction_failed"
            raise HTTPException(status_code=422, detail=detail) from error
        text = text.strip()
        if len(text.split()) < REPORT_MIN_WORDS:
            shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(status_code=422, detail="no_text_found")
        if len(text) > REPORT_MAX_CHARS:
            shutil.rmtree(folder, ignore_errors=True)
            raise HTTPException(status_code=422, detail="report_too_long")

        document = Document(
            group_id=proposal.group_id,
            proposal_id=proposal.id,
            type="idea_file",
            version=version,
            format=IDEA_FORMATS[ext],
            file_path=str(path),
            file_name=Path(file_name).name[:255],
            size_bytes=len(content),
            created_by=user.id,
        )
        self.db.add(document)
        self.db.flush()
        proposal.idea_document_id = document.id
        proposal.report_text = text
        proposal.input_mode = "upload"
        if proposal.status == "analyzed":
            proposal.status = "draft"  # the report no longer matches: analyse again
        self.db.commit()
        self.db.refresh(document)
        return document, len(text.split()), proposal.status

    def list_documents(self, proposal_id: int, user) -> list[Document]:
        proposal = self.get_for(proposal_id, user)
        return list(
            self.db.scalars(
                select(Document)
                .where(Document.proposal_id == proposal.id)
                .order_by(Document.version.desc(), Document.id)
            )
        )

    def document_file(self, document_id: int, user, upload_dir: Path) -> tuple[Path, Document]:
        """The file on disk of a document the user may see (group member or admin).

        Only paths inside the upload folder are served."""
        document = self.db.get(Document, document_id)
        if document is None or document.proposal_id is None:
            raise HTTPException(status_code=404, detail="document_not_found")
        self.get_for(document.proposal_id, user)  # 404 for other groups
        path = Path(document.file_path).resolve()
        root = upload_dir.resolve()
        if root not in path.parents or not path.is_file():
            raise HTTPException(status_code=404, detail="file_missing")
        return path, document

    # ── Final Scope ──────────────────────────────────────────────────────────

    def confirm_final_scope(self, proposal_id: int, data: FinalScopeCreate, user) -> dict:
        """Create or replace the group's Final Scope (one row per proposal, version + 1)."""
        proposal = self.get_for_member(proposal_id, user)
        if proposal.status not in SCOPE_EDITABLE:
            raise HTTPException(status_code=409, detail="analysis_required")

        category_ids = {data.primary_category_id, data.secondary_category_id} - {None}
        found = set(self.db.scalars(select(Category.id).where(Category.id.in_(category_ids))))
        if found != category_ids:
            raise HTTPException(status_code=422, detail="unknown_category")
        sdgs = list(self.db.scalars(select(SDG).where(SDG.number.in_(data.sdg_numbers))))
        if len(sdgs) != len(data.sdg_numbers):
            raise HTTPException(status_code=422, detail="unknown_sdg")

        scope = self.db.scalar(select(FinalScope).where(FinalScope.proposal_id == proposal.id))
        if scope is None:
            scope = FinalScope(proposal_id=proposal.id, version=1)
            self.db.add(scope)
        else:
            scope.version = (scope.version or 1) + 1
        scope.primary_category_id = data.primary_category_id
        scope.secondary_category_id = data.secondary_category_id
        scope.features = data.features.model_dump()
        scope.objectives = {"objectives": data.objectives}
        scope.is_current = True
        scope.confirmed_by = user.id
        scope.confirmed_at = datetime.now(UTC)
        scope.sdgs = sdgs
        proposal.status = "scope_confirmed"
        self.db.commit()
        self.db.refresh(scope)
        return scope_out(scope)

    def get_final_scope(self, proposal_id: int, user) -> dict:
        proposal = self.get_for(proposal_id, user)
        scope = self.db.scalar(select(FinalScope).where(FinalScope.proposal_id == proposal.id))
        if scope is None:
            raise HTTPException(status_code=404, detail="final_scope_not_found")
        return scope_out(scope)


def scope_out(scope: FinalScope) -> dict:
    objectives = scope.objectives or {}
    if isinstance(objectives, dict):
        objectives = objectives.get("objectives", [])
    return {
        "id": scope.id,
        "proposal_id": scope.proposal_id,
        "primary_category_id": scope.primary_category_id,
        "secondary_category_id": scope.secondary_category_id,
        "sdg_numbers": sorted(s.number for s in scope.sdgs),
        "features": scope.features or {},
        "objectives": [str(o) for o in objectives],
        "version": scope.version,
        "is_current": scope.is_current,
        "confirmed_by": scope.confirmed_by,
        "confirmed_at": scope.confirmed_at,
        "created_at": scope.created_at,
        "updated_at": scope.updated_at,
    }
