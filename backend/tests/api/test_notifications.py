"""Notifications, Project Record and the audit log list (Postgres test DB, mock LLM)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.ai import generation, jobs
from app.ai.embeddings import MockEmbedder
from app.ai.providers.base import LLMError
from app.ai.providers.mock_provider import MockProvider
from app.models.job import Job
from app.models.project_record import Notification, ProjectRecord
from tests.api.conftest import _login, _make_user
from tests.api.test_ai_jobs import FailingProvider, make_past_project, make_proposal, process
from tests.api.test_decisions import decide, generated_proposal, submit
from tests.api.test_generation import confirm_scope
from tests.api.test_reports import analysed_proposal, auth


def kinds(db, user_id):
    return [n.kind for n in db.scalars(select(Notification).where(Notification.user_id == user_id))]


# ── notifications from the jobs ──────────────────────────────────────────────


def test_analysis_ready_and_failed_notify_the_group(db, student_user, monkeypatch):
    process(db, make_past_project(db))
    proposal = make_proposal(db, student_user)
    job = Job(type="analyze_proposal", target_id=proposal.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(jobs, "get_provider", MockProvider)
    monkeypatch.setattr(jobs, "get_embedder", MockEmbedder)
    jobs.handle_analyze_proposal(db, job)
    assert kinds(db, student_user.id) == ["analysis_ready"]

    monkeypatch.setattr(jobs, "get_provider", FailingProvider)
    with pytest.raises(LLMError):
        jobs.handle_analyze_proposal(db, job)
    assert kinds(db, student_user.id) == ["analysis_ready", "analysis_failed"]


def test_proposal_ready_notifies_the_group(db, student_user, monkeypatch, tmp_path):
    proposal, _ = analysed_proposal(db, student_user)
    confirm_scope(db, proposal)
    job = Job(type="generate_proposal", target_id=proposal.id, status="running", attempts=1)
    db.add(job)
    db.commit()
    monkeypatch.setattr(generation, "get_provider", MockProvider)
    monkeypatch.setattr(generation, "_upload_dir", lambda: tmp_path)
    generation.handle_generate_proposal(db, job)
    n = db.scalar(select(Notification).where(Notification.kind == "proposal_ready"))
    assert n.user_id == student_user.id and n.link == "/proposal" and "version 1" in n.title


def test_submit_notifies_admins_and_decision_notifies_the_group(
    client, db, student_user, student_token, admin_user, admin_token
):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    assert kinds(db, admin_user.id) == ["proposal_submitted"]
    note = db.scalar(select(Notification).where(Notification.user_id == admin_user.id))
    assert note.link == f"/admin/review/{p.id}"
    decide(client, p.id, admin_token, "major_revision", "Narrow it down.")
    assert "decision" in kinds(db, student_user.id)


# ── notifications API ────────────────────────────────────────────────────────


def test_list_mark_read_and_read_all(client, db, student_user, student_token):
    from app.services.notification_service import notify_users

    notify_users(db, [student_user.id], "x", "First")
    notify_users(db, [student_user.id], "x", "Second")
    db.commit()
    r = client.get("/notifications", headers=auth(student_token)).json()
    assert r["unread"] == 2 and [n["title"] for n in r["items"]] == ["Second", "First"]

    nid = r["items"][0]["id"]
    assert client.patch(f"/notifications/{nid}/read", headers=auth(student_token)).json()["read_at"]
    assert client.get("/notifications", headers=auth(student_token)).json()["unread"] == 1

    _make_user(db, username="2023f-bse-066", full_name="O", roll_no="2023F-BSE-066")
    other = _login(client, "2023f-bse-066")["access_token"]
    assert client.patch(f"/notifications/{nid}/read", headers=auth(other)).status_code == 404
    assert client.get("/notifications", headers=auth(other)).json() == {"unread": 0, "items": []}

    assert client.post("/notifications/read-all", headers=auth(student_token)).json()["marked"] == 1
    assert client.get("/notifications", headers=auth(student_token)).json()["unread"] == 0


# ── Project Record ───────────────────────────────────────────────────────────


def test_acceptance_saves_the_project_record(client, db, student_user, student_token, admin_token):
    p = generated_proposal(db, student_user)
    url = f"/proposals/{p.id}/project-record"
    submit(client, p.id, student_token)
    assert client.get(url, headers=auth(student_token)).status_code == 404  # not accepted yet

    decide(client, p.id, admin_token, "accepted_with_modifications", "Good.", ["Add Urdu voice"])
    r = client.get(url, headers=auth(student_token))
    assert r.status_code == 200, r.text
    rec = r.json()
    assert rec["stage"] == "proposal_approved" and rec["conditions"] == ["Add Urdu voice"]
    scope = rec["approved_scope"]
    assert scope["primary_category"] == "E-Health" and scope["sdgs"] == [3]
    assert scope["features"][0]["title"] == "X-ray disease detection"
    assert (
        scope["objectives"] == ["Detect dental diseases early"] and scope["proposal_version"] == 1
    )
    assert client.get(url, headers=auth(admin_token)).status_code == 200

    _make_user(db, username="2023f-bse-067", full_name="O", roll_no="2023F-BSE-067")
    other = _login(client, "2023f-bse-067")["access_token"]
    assert client.get(url, headers=auth(other)).status_code == 404


def test_correction_away_from_acceptance_removes_the_record(
    client, db, student_user, student_token, admin_token
):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    decide(client, p.id, admin_token, "accepted")
    assert db.scalar(select(ProjectRecord).where(ProjectRecord.proposal_id == p.id))
    client.patch(
        f"/review/proposals/{p.id}/decision",
        json={"decision": "major_revision", "comments": "Rework", "reason": "Quota was full"},
        headers=auth(admin_token),
    )
    db.expire_all()
    assert db.scalar(select(ProjectRecord).where(ProjectRecord.proposal_id == p.id)) is None


# ── audit log list ───────────────────────────────────────────────────────────


def test_audit_log_list(client, db, student_user, student_token, admin_token):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    decide(client, p.id, admin_token, "accepted")
    client.put("/settings/max_group_size", json={"value": 3}, headers=auth(admin_token))

    r = client.get("/audit-logs", headers=auth(admin_token)).json()
    actions = [i["action"] for i in r["items"]]
    assert {
        "proposal.submitted",
        "decision.recorded",
        "project_record.saved",
        "settings.updated",
    } <= set(actions)
    first = next(i for i in r["items"] if i["action"] == "decision.recorded")
    assert first["actor"] == "Admin User" and first["details"]["decision"] == "accepted"

    only = client.get("/audit-logs?action=decision.", headers=auth(admin_token)).json()
    assert {i["action"] for i in only["items"]} == {"decision.recorded"}
    assert client.get("/audit-logs", headers=auth(student_token)).status_code == 403
