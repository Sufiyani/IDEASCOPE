"""AI worker jobs against the real Postgres test database (mock LLM, mock embedder: free)."""

from __future__ import annotations

import hashlib

import pytest
from sqlalchemy import func, select

from app.ai import jobs
from app.ai.embeddings import MockEmbedder
from app.ai.providers.base import LLMError
from app.ai.providers.mock_provider import MockProvider
from app.core.constants import MAX_JOB_ATTEMPTS
from app.models.ai import Analysis, LLMUsageRow, PastProjectFeature
from app.models.group import Group, GroupMember
from app.models.job import Job
from app.models.past_project import PastProject
from app.models.past_project_sdg import past_project_sdgs
from app.models.proposal import Proposal

ABSTRACT = (
    "ToothScan is a mobile app where patients send periapical X-ray images. A deep learning "
    "model gives a quick diagnosis of common dental diseases."
)


def make_past_project(db, title="ToothScan AI", abstract=ABSTRACT) -> PastProject:
    project = PastProject(
        batch="2022F",
        title=title,
        abstract=abstract,
        abstract_words=len(abstract.split()),
        content_hash=hashlib.sha256((title + abstract).encode()).hexdigest(),
        status="pending",
        needs_review=False,
    )
    db.add(project)
    db.commit()
    return project


def make_proposal(db, student) -> Proposal:
    group = Group(name="Team A", batch="2023F", leader_id=student.id)
    db.add(group)
    db.flush()
    db.add(GroupMember(group_id=group.id, user_id=student.id))
    proposal = Proposal(
        group_id=group.id,
        year=2026,
        title="Dental AI",
        project_type="product_service",
        form_data={"title": "Dental AI", "features": ["X-ray disease detection"], "sdgs": [3]},
        idea_text="Daant ki bimariyan X-ray se pehchanne wali AI app",
        status="draft",
        created_by=student.id,
    )
    db.add(proposal)
    db.commit()
    return proposal


def process(db, project):
    jobs.process_past_project(db, project, MockProvider(), MockEmbedder())
    db.commit()
    db.refresh(project)


class FailingProvider(MockProvider):
    def complete_json(self, task, system, user, output_model, effort="medium"):
        raise LLMError("answer did not match the schema (after 3 attempt(s))")


# ── process_abstract ─────────────────────────────────────────────────────────


def test_processing_saves_extraction_features_sdgs_and_vectors(db):
    project = make_past_project(db)
    process(db, project)

    assert project.status == "completed"
    assert project.extracted["primary_category"] == "E-Health"
    assert project.problem and project.method
    assert project.primary_category_id == 3  # E-Health
    assert project.secondary_category_id == 1  # Artificial Intelligence and Big Data
    assert len(project.emb_abstract) == 1024
    features = db.scalars(
        select(PastProjectFeature).where(PastProjectFeature.past_project_id == project.id)
    ).all()
    assert [f.is_generic for f in features] == [False, True]
    assert all(len(f.embedding) == 1024 for f in features)
    sdgs = db.execute(
        select(past_project_sdgs.c.sdg_number, past_project_sdgs.c.source).where(
            past_project_sdgs.c.past_project_id == project.id
        )
    ).all()
    assert sorted(sdgs) == [(3, "claude"), (9, "claude")]
    assert db.scalar(select(func.count()).select_from(LLMUsageRow)) == 1


def test_reprocessing_keeps_file_sdgs_and_replaces_features(db):
    project = make_past_project(db)
    db.execute(
        past_project_sdgs.insert().values(past_project_id=project.id, sdg_number=3, source="file")
    )
    db.commit()
    process(db, project)
    process(db, project)  # second run must not duplicate anything

    sdgs = dict(
        db.execute(
            select(past_project_sdgs.c.sdg_number, past_project_sdgs.c.source).where(
                past_project_sdgs.c.past_project_id == project.id
            )
        ).all()
    )
    assert sdgs == {3: "file", 9: "claude"}
    count = db.scalar(select(func.count()).where(PastProjectFeature.past_project_id == project.id))
    assert count == 2


def test_failed_extraction_marks_review_and_stops_retries(db, monkeypatch):
    project = make_past_project(db)
    job = Job(type="process_abstract", target_id=project.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(jobs, "get_provider", FailingProvider)
    monkeypatch.setattr(jobs, "get_embedder", MockEmbedder)

    with pytest.raises(LLMError):
        jobs.handle_process_abstract(db, job)
    db.refresh(project)
    assert project.status == "review_required" and project.needs_review
    assert job.attempts == MAX_JOB_ATTEMPTS  # the worker will not pay for a retry


# ── analyze_proposal ─────────────────────────────────────────────────────────


def test_analysis_saves_a_readiness_report(db, student_user):
    process(db, make_past_project(db))
    process(
        db, make_past_project(db, "Law Helper", "A chatbot that answers contract law questions.")
    )
    proposal = make_proposal(db, student_user)

    analysis = jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    db.commit()
    db.refresh(analysis)

    assert proposal.status == "analyzed"
    assert analysis.is_latest and analysis.band in ("safe", "warning", "high_risk")
    assert analysis.idea_profile["summary"]
    assert len(analysis.emb_idea) == 1024
    assert len(analysis.matches) == 2 and analysis.matches[0].rank == 1
    assert analysis.matches[0].feature_matrix  # the closest project is always compared
    assert analysis.primary_category_id == 3
    assert analysis.report["classification"]["primary_category"] == "E-Health"
    assert len(analysis.suggestions) == 1 and analysis.suggestions[0].status == "pending"
    assert analysis.quota_status == []  # no designed quotas table yet -> no warnings


def test_running_again_keeps_one_latest_analysis(db, student_user):
    process(db, make_past_project(db))
    proposal = make_proposal(db, student_user)
    first = jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    db.commit()
    second = jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    db.commit()
    db.refresh(first)

    assert not first.is_latest and second.is_latest
    latest = db.scalar(
        select(func.count()).where(Analysis.proposal_id == proposal.id, Analysis.is_latest)
    )
    assert latest == 1


def test_analysis_with_empty_knowledge_base_still_reports(db, student_user):
    proposal = make_proposal(db, student_user)
    analysis = jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    db.commit()
    assert analysis.no_similar_project and analysis.matches == []
    assert float(analysis.score) == 0.0 and analysis.band == "safe"


def test_failed_analysis_resets_status_and_stops_retries(db, student_user, monkeypatch):
    proposal = make_proposal(db, student_user)
    job = Job(type="analyze_proposal", target_id=proposal.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(jobs, "get_provider", FailingProvider)
    monkeypatch.setattr(jobs, "get_embedder", MockEmbedder)

    with pytest.raises(LLMError):
        jobs.handle_analyze_proposal(db, job)
    db.refresh(proposal)
    assert proposal.status == "draft"
    assert job.attempts == MAX_JOB_ATTEMPTS


def test_quota_warning_uses_the_quotas_table_and_accepted_proposals(db, student_user):
    """Design 4.20 quotas + accepted proposals (final_scopes) drive the warning."""
    from sqlalchemy import text

    process(db, make_past_project(db))
    # this year's limits: E-Health (id 3) max 2, SDG 3 max 1
    db.execute(
        text(
            "INSERT INTO quotas (year, kind, category_id, sdg_number, max_count) VALUES "
            "(2026, 'category', 3, NULL, 2), (2026, 'sdg', NULL, 3, 1)"
        )
    )
    # one accepted proposal with E-Health and SDG 3
    accepted = make_proposal(db, student_user)
    accepted.status = "accepted"
    db.flush()
    scope_id = db.execute(
        text(
            "INSERT INTO final_scopes (proposal_id, primary_category_id, features, version, "
            "is_current, objectives, confirmed_at) VALUES (:p, 3, '[]', 1, true, '[]', now()) "
            "RETURNING id"
        ),
        {"p": accepted.id},
    ).scalar()
    db.execute(
        text("INSERT INTO final_scope_sdgs (final_scope_id, sdg_number) VALUES (:s, 3)"),
        {"s": scope_id},
    )
    db.commit()

    context = jobs.load_quota_context(db, 2026)
    assert context.category_limits == {"E-Health": 2}
    assert context.accepted_categories == {"E-Health": 1}
    assert context.accepted_sdgs == {3: 1}

    other = make_second_proposal(db, student_user)
    analysis = jobs.analyze_proposal(db, other, MockProvider(), MockEmbedder())
    db.commit()
    levels = {w["name"]: w["level"] for w in analysis.quota_status}
    assert levels == {"SDG 3": "full"}  # E-Health 1 of 2 is below 80%, SDG 3 is full


def make_second_proposal(db, student) -> Proposal:
    group_id = db.scalar(select(GroupMember.group_id).where(GroupMember.user_id == student.id))
    proposal = Proposal(
        group_id=group_id,
        year=2026,
        title="Second idea",
        project_type="product_service",
        form_data={"title": "Second idea"},
        idea_text="Dental AI app",
        status="draft",
        created_by=student.id,
    )
    db.add(proposal)
    db.commit()
    return proposal


class RecordingProvider(MockProvider):
    """The mock answers, and remembers what the Idea Profile call was given."""

    def __init__(self):
        self.idea_messages: list[str] = []

    def complete_json(self, task, system, user, output_model, effort="medium"):
        if task == "idea_profile":
            self.idea_messages.append(user)
        return super().complete_json(task, system, user, output_model, effort)


def test_upload_mode_reads_the_whole_report_and_not_the_form(db, student_user):
    """Two separate ways: the uploaded report or the form, never both at once."""
    process(db, make_past_project(db))
    proposal = make_proposal(db, student_user)
    proposal.idea_text = "FORM IDEA TEXT"
    proposal.form_data = {"problem": "FORM PROBLEM", "category": "E-Health", "sdgs": [3]}
    # a long report: its last section must reach the AI too (nothing cut at 50,000 chars)
    proposal.report_text = "Executive summary. " + "word " * 30_000 + "LAST SECTION: features."
    proposal.input_mode = "upload"
    db.commit()

    provider = RecordingProvider()
    jobs.analyze_proposal(db, proposal, provider, MockEmbedder())
    message = provider.idea_messages[0]
    assert "LAST SECTION: features." in message and "Executive summary." in message
    assert "FORM IDEA TEXT" not in message and "FORM PROBLEM" not in message
    assert proposal.title in message  # the title stays

    proposal.input_mode = "form"  # switching back: the form again, not the report
    proposal.status = "draft"
    db.commit()
    jobs.analyze_proposal(db, proposal, provider, MockEmbedder())
    message = provider.idea_messages[1]
    assert "FORM IDEA TEXT" in message and "FORM PROBLEM" in message
    assert "LAST SECTION" not in message
