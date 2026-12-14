"""Database side of proposal generation: the generate_proposal worker job.

Job target = proposals.id. Needs a confirmed Final Scope and a Readiness Report.

1. Collect the input: Final Scope (features, objectives, category, SDGs), the
   latest analysis (Idea Profile, compared past projects), the group members,
   the form, and the SSUET milestones (setting "fyp_milestones", else defaults).
2. Claude writes the sections and the plan (app.ai.proposal_writer) and the
   diagrams (app.ai.diagrams); code checks everything.
3. matplotlib draws the Gantt chart, docxtpl fills the SSUET form, LibreOffice
   makes the PDF.
4. Each run is a new version in documents (type 'proposal', one row per format).
   Files go to <upload_dir>/proposals/<proposal id>/v<version>/.

Like the other AI jobs, a failed Claude call marks the job as used up, so the
worker never repeats paid calls. Missing tools (PlantUML, LibreOffice) do not
stop the job: the proposal is made without diagrams or PDF and the job result
says what is missing.
"""

from __future__ import annotations

import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.defense import DefenseInput, suggest_defense_questions
from app.ai.diagrams import make_diagrams
from app.ai.extraction import IdeaProfile
from app.ai.jobs import _record_usage, _stop_retries
from app.ai.pipelines import NO_SIMILAR_COSINE, run_together
from app.ai.proposal_writer import (
    ProposalInput,
    ScopeFeature,
    SimilarProjectRef,
    build_written,
    check_written,
    section_parts,
    write_plan,
    write_sections,
)
from app.ai.providers.base import LLMError, LLMProvider
from app.ai.providers.factory import get_provider
from app.ai.report_references import extract_references, without_past_projects
from app.docgen.gantt import DEFAULT_MILESTONES, Milestone, draw_gantt
from app.docgen.pdf import PdfError, docx_to_pdf
from app.docgen.proposal_doc import Diagram, Member, ProposalDocument, render_docx
from app.models.ai import Analysis
from app.models.category import Category
from app.models.document import Document
from app.models.final_scope import FinalScope
from app.models.group import Group, GroupMember
from app.models.past_project import PastProject
from app.models.proposal import Proposal
from app.models.setting import Setting
from app.models.user import User
from app.services.notification_service import notify_group

GENERATABLE = ("scope_confirmed", "generated", "major_revision")
MATCHED_LABELS = ("matched", "partial")


class GenerationError(ValueError):
    """The proposal cannot be generated yet (a user-facing reason in `code`)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ── input collection ─────────────────────────────────────────────────────────


def _norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def scope_features(raw) -> list[ScopeFeature]:
    """Read final_scopes.features in any of the shapes the API may store.

    Accepted: ["title", ...], [{"title"/"name"/"feature", "description", "source"}, ...],
    or a dict holding such a list under "features" or "items".
    """
    if isinstance(raw, dict):
        raw = raw.get("features", raw.get("items", []))
    out = []
    for item in raw or []:
        if isinstance(item, str):
            title, description, source = item, "", ""
        elif isinstance(item, dict):
            title = item.get("title") or item.get("name") or item.get("feature") or ""
            description = item.get("description") or item.get("text") or ""
            source = item.get("source") or ""
        else:
            continue
        if str(title).strip():
            feature = ScopeFeature(str(title).strip(), str(description).strip())
            feature.distinctive = source in ("suggestion", "ai")  # passed the overlap check
            out.append(feature)
    return out


def scope_objectives(raw) -> list[str]:
    if isinstance(raw, dict):
        raw = raw.get("objectives", raw.get("items", []))
    return [str(o).strip() for o in raw or [] if str(o).strip()]


def _feature_name(row: dict) -> str:
    """Student feature name in a saved feature matrix row (similar_matches.feature_matrix)."""
    return str(row.get("feature_name") or row.get("feature") or "")


def mark_distinctive(features: list[ScopeFeature], analysis: Analysis) -> None:
    """A student feature is distinctive when no compared project has it (matched or partial)."""
    covered, compared = set(), set()
    for m in analysis.matches:
        for row in m.feature_matrix or []:
            name = _norm(_feature_name(row))
            compared.add(name)
            if row.get("status") in MATCHED_LABELS:
                covered.add(name)
    for f in features:
        name = _norm(f.title)
        if name in compared:
            f.distinctive = name not in covered


def _members(db: Session, group_id: int) -> list[Member]:
    group = db.get(Group, group_id)
    rows = db.execute(
        select(User)
        .join(GroupMember, GroupMember.user_id == User.id)
        .where(GroupMember.group_id == group_id)
        .order_by(GroupMember.joined_at, User.id)
    ).scalars()
    users = list(rows)
    users.sort(key=lambda u: u.id != (group.leader_id if group else None))  # leader first
    return [Member(u.full_name, u.roll_no or "", u.email or "") for u in users]


def _sdgs(db: Session, scope: FinalScope, proposal: Proposal, analysis: Analysis) -> list[int]:
    numbers = sorted({s.number for s in scope.sdgs})
    if numbers:
        return numbers
    from_form = [int(n) for n in (proposal.form_data or {}).get("sdgs", []) if str(n).isdigit()]
    if from_form:
        return sorted(set(from_form))
    return sorted({int(s["number"]) for s in analysis.sdgs or [] if "number" in s})


def _similar_refs(db: Session, analysis: Analysis) -> list[SimilarProjectRef]:
    refs = []
    # only related projects become references: the top 3 are always compared, but an
    # unrelated one (cosine below NO_SIMILAR_COSINE) would only pad the literature review
    compared = [
        m
        for m in sorted(analysis.matches, key=lambda m: m.rank)
        if m.feature_matrix and m.cosine is not None and float(m.cosine) >= NO_SIMILAR_COSINE
    ]
    for m in compared:
        project = db.get(PastProject, m.past_project_id) if m.past_project_id else None
        if project is None:
            continue
        summary = (
            " ".join(x for x in (project.problem, project.method) if x) or (project.abstract[:600])
        )
        matrix = m.feature_matrix or []
        refs.append(
            SimilarProjectRef(
                title=project.title,
                batch=project.batch,
                summary=summary,
                matched=[_feature_name(r) for r in matrix if r.get("status") == "matched"],
                partial=[_feature_name(r) for r in matrix if r.get("status") == "partial"],
            )
        )
    return refs


def _milestones(db: Session) -> list[Milestone]:
    setting = db.scalar(select(Setting).where(Setting.key == "fyp_milestones"))
    try:
        values = [Milestone(str(m["name"]), int(m["week"])) for m in (setting.value or [])]
    except (AttributeError, KeyError, TypeError, ValueError):
        values = []
    return sorted(values, key=lambda m: m.week) or list(DEFAULT_MILESTONES)


def _form_text(form_data: dict | None) -> dict[str, str]:
    skip = {"sdgs", "category", "features", "title", "supervisors", "letters"}
    return {
        k: "; ".join(map(str, v)) if isinstance(v, list) else str(v)
        for k, v in (form_data or {}).items()
        if k not in skip and v not in (None, "", [])
    }


def _list(value) -> list[str]:
    if isinstance(value, str):
        value = [v for v in value.replace(";", "\n").split("\n")]
    return [str(v).strip() for v in value or [] if str(v).strip()]


def collect_input(db: Session, proposal: Proposal) -> tuple[ProposalInput, list[Member], Analysis]:
    scope = db.scalar(
        select(FinalScope)
        .where(FinalScope.proposal_id == proposal.id)
        .order_by(FinalScope.id.desc())
    )
    if scope is None:
        raise GenerationError("final_scope_missing")
    analysis = db.scalar(
        select(Analysis).where(Analysis.proposal_id == proposal.id, Analysis.is_latest.is_(True))
    )
    if analysis is None:
        raise GenerationError("analysis_missing")
    features = scope_features(scope.features)
    if not features:
        raise GenerationError("final_scope_has_no_features")
    mark_distinctive(features, analysis)
    members = _members(db, proposal.group_id)
    if not members:
        raise GenerationError("group_has_no_members")
    category = db.get(Category, scope.primary_category_id)
    profile = IdeaProfile.model_validate(analysis.idea_profile)
    data = ProposalInput(
        title=proposal.title,
        project_type=proposal.project_type or "product_service",
        profile=profile,
        features=features,
        objectives=scope_objectives(scope.objectives) or profile.objectives,
        members=[m.name for m in members],
        primary_category=category.name if category else "Other",
        sdgs=_sdgs(db, scope, proposal, analysis),
        form=_form_text(proposal.form_data),
        similar=_similar_refs(db, analysis),
        milestones=_milestones(db),
    )
    if proposal.input_mode == "upload" and proposal.report_text:
        data.student_references = without_past_projects(
            extract_references(proposal.report_text), [s.title for s in data.similar]
        )
    return data, members, analysis


# ── the job ──────────────────────────────────────────────────────────────────


def _upload_dir() -> Path:
    try:
        from app.core.config import settings

        return Path(settings.upload_dir)
    except Exception:  # noqa: BLE001 (tests without a full .env)
        return Path(os.getenv("UPLOAD_DIR", "/data/uploads"))


def _next_version(db: Session, proposal_id: int) -> int:
    current = db.scalar(
        select(func.max(Document.version)).where(
            Document.proposal_id == proposal_id, Document.type == "proposal"
        )
    )
    return (current or 0) + 1


def generate_proposal(
    db: Session,
    proposal: Proposal,
    provider: LLMProvider,
    created_by: int,
    job_id: int | None = None,
    upload_dir: Path | None = None,
) -> tuple[list[Document], list[str]]:
    """Write and save a new proposal version (no commit). Returns the documents and notes."""
    data, members, analysis = collect_input(db, proposal)
    version = _next_version(db, proposal.id)
    folder = (upload_dir or _upload_dir()) / "proposals" / str(proposal.id) / f"v{version}"
    if folder.exists():
        shutil.rmtree(folder)  # left over from a crashed run of the same version
    folder.mkdir(parents=True)

    # 1. the text sections (the long call); everything below needs them
    sections, sections_usage = write_sections(data, provider)
    parts = section_parts(data, sections)
    defense_request = _defense_request(db, proposal, analysis, data, parts)

    # 2. plan, diagrams and defense questions only need the sections, not each other:
    #    they are sent to Claude at the same time (same prompts and inputs as before)
    with run_together(max_workers=3) as run:
        planning = run(write_plan, data, sections, provider)
        drawing = run(
            make_diagrams,
            data.title,
            [f.title for f in parts.features],
            parts.texts["methodology"],
            folder,
            provider,
        )
        questioning = run(_ask_defense_questions, defense_request, provider)
        plan, plan_usage = planning.result()
        diagrams, diagram_usage, diagram_notes = drawing.result()
        defense = questioning.result()

    written = build_written(data, parts, plan)
    problems = check_written(written)
    _record_usage(db, [sections_usage, plan_usage] + diagram_usage, job_id)
    if problems:
        raise LLMError("proposal incomplete: " + "; ".join(problems))
    notes = written.notes + diagram_notes

    gantt = draw_gantt(written.schedule, data.milestones, folder / "gantt.png")
    form = proposal.form_data or {}
    document = ProposalDocument(
        title=data.title,
        members=members,
        project_type=data.project_type,
        primary_category=data.primary_category,
        sdgs=data.sdgs,
        background=written.background,
        literature=written.literature,
        problem=written.problem,
        features=written.features,
        tools=written.tools,
        methodology=written.methodology,
        diagrams=[Diagram(d.image, d.caption) for d in diagrams],
        planning_intro=written.planning_intro,
        gantt=gantt,
        schedule=written.schedule,
        references=written.references,
        letters=_list(form.get("letters")) or ["None required."],
        supervisors=_list(form.get("supervisors")),
    )
    base = "".join(c if c.isalnum() else "_" for c in data.title)[:60].strip("_") or "proposal"
    docx = render_docx(document, folder / f"{base}_v{version}.docx")
    files = [("docx", docx)]
    try:
        files.append(("pdf", docx_to_pdf(docx)))
    except PdfError as exc:
        notes.append(f"PDF not made: {exc}")

    saved = []
    for fmt, path in files:
        row = Document(
            group_id=proposal.group_id,
            proposal_id=proposal.id,
            type="proposal",
            version=version,
            format=fmt,
            file_path=str(path),
            file_name=path.name,
            size_bytes=path.stat().st_size,
            created_by=created_by,
        )
        db.add(row)
        saved.append(row)
    notes += _save_defense_questions(db, analysis, defense, job_id)
    proposal.status = "generated"
    return saved, notes


def _defense_request(db, proposal, analysis, data, parts) -> DefenseInput:
    """Input for the suggested defense questions (reads the database, so it runs before
    the parallel calls, in the job's own thread)."""
    from app.services.review_ai_service import recommendation_for

    rec = recommendation_for(db, proposal, analysis)
    issues = (rec.reasons if rec.label != "accept" else []) + rec.notes
    return DefenseInput(
        title=data.title,
        objectives=data.objectives,
        features=[(f.title, f.distinctive) for f in parts.features],
        methodology=parts.texts["methodology"],
        tools=[t.name for t in parts.tools],
        constraints=data.constraints,
        score=float(analysis.score),
        band=analysis.band,
        similar=[(s.title, s.matched + s.partial) for s in data.similar],
        issues=issues,
    )


def _ask_defense_questions(request: DefenseInput, provider: LLMProvider):
    """The questions and usage, or the error as a note: a failure here does not undo the
    proposal, the questions are only a help for the committee."""
    try:
        return suggest_defense_questions(request, provider)
    except LLMError as exc:
        return exc


def _save_defense_questions(db, analysis, defense, job_id) -> list[str]:
    """Suggested defense questions for the committee, saved on the analysis (admins only)."""
    if isinstance(defense, LLMError):
        return [f"defense questions not made: {defense}"]
    questions, usage = defense
    _record_usage(db, [usage], job_id)
    analysis.defense_questions = [q.model_dump() for q in questions]
    analysis.defense_generated_at = datetime.now(UTC)
    return []


def handle_generate_proposal(db: Session, job) -> None:
    proposal = db.get(Proposal, job.target_id)
    if proposal is None:
        _stop_retries(job)
        raise ValueError(f"proposal {job.target_id} not found")
    if proposal.status not in GENERATABLE:
        _stop_retries(job)
        raise GenerationError(f"cannot_generate_in_status_{proposal.status}")
    previous = proposal.status
    proposal.status = "generating"
    db.commit()
    created_by = job.created_by or proposal.created_by
    try:
        documents, notes = generate_proposal(db, proposal, get_provider(), created_by, job.id)
        db.flush()
    except (LLMError, GenerationError):
        db.rollback()
        proposal.status = previous
        _stop_retries(job)
        notify_group(
            db,
            proposal.group_id,
            "proposal_failed",
            "The proposal could not be generated",
            "Please try again.",
            "/proposal",
        )
        db.commit()
        raise
    job.result = {
        "version": documents[0].version,
        "document_ids": [d.id for d in documents],
        "formats": [d.format for d in documents],
        "notes": notes,
    }
    notify_group(
        db,
        proposal.group_id,
        "proposal_ready",
        f"Proposal version {documents[0].version} is ready",
        proposal.title,
        "/proposal",
    )
    db.commit()
