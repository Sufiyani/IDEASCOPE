"""Proposal generation job and endpoint (Postgres test DB, mock LLM; PlantUML and
LibreOffice are used when installed, as in the Docker image)."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text

from app.ai import generation
from app.ai.providers.mock_provider import MockProvider
from app.models.document import Document
from app.models.final_scope import FinalScope
from app.models.job import Job
from tests.api.test_ai_jobs import make_past_project, make_proposal, process
from tests.api.test_reports import analysed_proposal, auth


def confirm_scope(db, proposal, features=None, sdgs=(3,)):
    scope = FinalScope(
        proposal_id=proposal.id,
        primary_category_id=3,  # E-Health
        features=features
        if features is not None
        else {
            "features": [
                {"title": "X-ray disease detection", "description": "Finds caries."},
                {"title": "Urdu voice result", "source": "suggestion"},
            ]
        },
        objectives={"objectives": ["Detect dental diseases early"]},
    )
    db.add(scope)
    db.flush()
    for n in sdgs:
        db.execute(
            text("INSERT INTO final_scope_sdgs (final_scope_id, sdg_number) VALUES (:s, :n)"),
            {"s": scope.id, "n": n},
        )
    proposal.status = "scope_confirmed"
    # the mock embedder gives low cosines; mark ToothScan AI (rank 1) as a related project
    db.execute(
        text(
            "UPDATE similar_matches SET cosine = CASE WHEN rank = 1 THEN 0.80 ELSE 0.30 END "
            "WHERE analysis_id IN (SELECT id FROM analyses WHERE proposal_id = :p)"
        ),
        {"p": proposal.id},
    )
    db.commit()
    return scope


def test_generation_saves_a_new_version_each_time(db, student_user, tmp_path):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)

    docs, notes = generation.generate_proposal(
        db, proposal, MockProvider(), student_user.id, upload_dir=tmp_path
    )
    db.commit()
    assert proposal.status == "generated"
    assert docs[0].version == 1 and docs[0].format == "docx" and docs[0].type == "proposal"
    assert [d.format for d in docs] == ["docx", "pdf"]  # LibreOffice is in the Docker image
    path = tmp_path / "proposals" / str(proposal.id) / "v1"
    assert (path / docs[0].file_name).is_file() and docs[0].size_bytes > 10_000
    assert (path / "gantt.png").is_file()
    assert (path / docs[1].file_name).read_bytes().startswith(b"%PDF")
    assert len(list(path.glob("diagram_*.png"))) == 3  # PlantUML is in the Docker image
    assert notes == ["feature 'Urdu voice result' has no description"]  # the mock wrote one

    docs2, _ = generation.generate_proposal(
        db, proposal, MockProvider(), student_user.id, upload_dir=tmp_path
    )
    db.commit()
    assert docs2[0].version == 2
    versions = db.scalars(select(Document.version).where(Document.proposal_id == proposal.id))
    assert set(versions) == {1, 2}


def test_input_uses_scope_members_and_compared_projects(db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal, sdgs=(3, 9))
    data, members, _ = generation.collect_input(db, proposal)
    assert [f.title for f in data.features] == ["X-ray disease detection", "Urdu voice result"]
    assert data.features[1].distinctive  # accepted suggestion
    assert data.objectives == ["Detect dental diseases early"]
    assert data.primary_category == "E-Health" and data.sdgs == [3, 9]
    assert members[0].roll_no == student_user.roll_no
    assert [s.title for s in data.similar] == ["ToothScan AI"]  # only related projects


def test_unrelated_compared_projects_are_not_references(db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)
    db.execute(text("UPDATE similar_matches SET cosine = 0.40"))
    db.commit()
    data, _, _ = generation.collect_input(db, proposal)
    assert data.similar == []  # the literature review then says no related project was found


def test_an_uploaded_report_brings_its_own_references(db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)
    report = (
        "Our dental app builds on deep learning [1].\n"
        "References\n"
        "[1] He, K. et al. Deep Residual Learning for Image Recognition. CVPR,\n"
        "2016.\n"
        '[2] "ToothScan AI," Final Year Project, Batch 2022F.\n'
    )
    proposal.report_text = report
    db.commit()
    data, _, _ = generation.collect_input(db, proposal)
    assert data.student_references == []  # form mode: the report is not read

    proposal.input_mode = "upload"
    db.commit()
    data, _, _ = generation.collect_input(db, proposal)
    # wrapped line joined; the past project is already reference [1] from the analysis
    assert data.student_references == [
        "He, K. et al. Deep Residual Learning for Image Recognition. CVPR, 2016."
    ]
    assert len(data.references) == 2 and "ToothScan AI" in data.references[0]


def test_sdgs_fall_back_to_the_form_when_the_scope_has_none(db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal, sdgs=())
    data, _, _ = generation.collect_input(db, proposal)
    assert data.sdgs == [3]  # form_data["sdgs"] of make_proposal


def test_feature_shapes_are_all_accepted():
    assert [f.title for f in generation.scope_features(["A", " ", "B"])] == ["A", "B"]
    assert [f.title for f in generation.scope_features([{"name": "C"}, 5])] == ["C"]
    assert [f.title for f in generation.scope_features({"items": [{"feature": "D"}]})] == ["D"]


def test_generation_needs_a_scope_and_features(db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    with pytest.raises(generation.GenerationError, match="final_scope_missing"):
        generation.collect_input(db, proposal)
    confirm_scope(db, proposal, features={"features": []})
    with pytest.raises(generation.GenerationError, match="final_scope_has_no_features"):
        generation.collect_input(db, proposal)


def test_job_handler_resets_status_and_never_retries_on_failure(db, student_user, monkeypatch):
    from app.ai.providers.base import LLMError
    from app.core.constants import MAX_JOB_ATTEMPTS

    class Failing(MockProvider):
        def complete_json(self, *a, **k):
            raise LLMError("schema mismatch after 3 attempts")

    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)
    job = Job(type="generate_proposal", target_id=proposal.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(generation, "get_provider", Failing)
    with pytest.raises(LLMError):
        generation.handle_generate_proposal(db, job)
    db.refresh(proposal)
    assert proposal.status == "scope_confirmed" and job.attempts == MAX_JOB_ATTEMPTS
    assert db.scalar(select(Document.id).where(Document.proposal_id == proposal.id)) is None


def test_job_handler_success(db, student_user, monkeypatch, tmp_path):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)
    job = Job(type="generate_proposal", target_id=proposal.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(generation, "get_provider", MockProvider)
    monkeypatch.setattr(generation, "_upload_dir", lambda: tmp_path)
    generation.handle_generate_proposal(db, job)
    assert job.result["version"] == 1 and "docx" in job.result["formats"]
    assert proposal.status == "generated"


# ── endpoint ─────────────────────────────────────────────────────────────────


def test_generate_endpoint_queues_one_job(client, db, student_user, student_token, admin_token):
    proposal, _ = analysed_proposal(db, student_user)
    url = f"/proposals/{proposal.id}/generate"

    r = client.post(url, headers=auth(student_token))
    assert r.status_code == 409 and r.json()["detail"] == "final_scope_not_confirmed"

    confirm_scope(db, proposal)
    assert client.post(url, headers=auth(admin_token)).status_code == 403
    r = client.post(url, headers=auth(student_token))
    assert r.status_code == 202, r.text
    job = db.get(Job, r.json()["job_id"])
    assert job.type == "generate_proposal" and job.target_id == proposal.id

    r = client.post(url, headers=auth(student_token))  # double click
    assert r.status_code == 409 and r.json()["detail"] == "generation_running"


def test_generate_endpoint_rejects_other_groups(client, db, student_user):
    from tests.api.conftest import _login, _make_user

    process(db, make_past_project(db))
    proposal = make_proposal(db, student_user)
    _make_user(db, username="2023f-bse-098", full_name="Other", roll_no="2023F-BSE-098")
    other = _login(client, "2023f-bse-098")["access_token"]
    r = client.post(f"/proposals/{proposal.id}/generate", headers=auth(other))
    assert r.status_code == 403


# ── plan, diagrams and defense questions run together (Member 1) ────────────


class RecordingMock(MockProvider):
    def __init__(self, delay=0.0):
        import threading

        self.calls, self.delay, self.active, self.peak = [], delay, 0, 0
        self.lock = threading.Lock()

    def complete_json(self, task, system, user, output_model, effort="medium"):
        import time

        with self.lock:
            self.calls.append((task, user))
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if self.delay and task in ("project_plan", "proposal_diagrams", "defense_questions"):
                time.sleep(self.delay)
            return super().complete_json(task, system, user, output_model, effort)
        finally:
            with self.lock:
                self.active -= 1


def test_parallel_generation_asks_the_same_questions(db, student_user, tmp_path, monkeypatch):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)

    runs = {}
    for parallel in (False, True):
        monkeypatch.setenv("AI_PARALLEL", "1" if parallel else "0")
        provider = RecordingMock(delay=0.3)
        docs, notes = generation.generate_proposal(
            db, proposal, provider, student_user.id, upload_dir=tmp_path / str(parallel)
        )
        db.commit()
        analysis = db.scalar(
            select(generation.Analysis).where(generation.Analysis.proposal_id == proposal.id)
        )
        runs[parallel] = (provider, [d.format for d in docs], notes, analysis.defense_questions)

    seq, par = runs[False], runs[True]
    assert sorted(seq[0].calls) == sorted(par[0].calls)  # same prompts and inputs
    assert seq[1] == par[1] == ["docx", "pdf"]
    assert seq[2] == par[2]  # same notes
    assert seq[3] and seq[3] == par[3]  # defense questions saved, identical
    assert seq[0].peak == 1 and par[0].peak == 3  # plan + diagrams + defense together
    assert par[0].calls[0][0] == "proposal_sections"  # sections first
