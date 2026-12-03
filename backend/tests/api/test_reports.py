"""Readiness Report and suggestion endpoints (Postgres test DB, mock LLM and embedder)."""

from __future__ import annotations

from app.ai import jobs
from app.ai.embeddings import MockEmbedder
from app.ai.providers.mock_provider import MockProvider
from tests.api.conftest import _login, _make_user
from tests.api.test_ai_jobs import make_past_project, make_proposal, process


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def analysed_proposal(db, student):
    process(db, make_past_project(db))
    proposal = make_proposal(db, student)
    analysis = jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    db.commit()
    return proposal, analysis


def test_group_member_reads_the_report(client, db, student_user, student_token):
    proposal, analysis = analysed_proposal(db, student_user)
    r = client.get(f"/proposals/{proposal.id}/report", headers=auth(student_token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["analysis_id"] == analysis.id and data["proposal_status"] == "analyzed"
    assert data["band"] in ("safe", "warning", "high_risk")
    assert data["similar_projects"][0]["title"] == "ToothScan AI"
    assert data["similar_projects"][0]["compared"] is True
    assert data["classification"]["primary_category"] == "E-Health"
    assert len(data["suggestions"]) == 1


def test_other_students_cannot_read_it(client, db, student_user):
    proposal, _ = analysed_proposal(db, student_user)
    _make_user(db, username="2023f-bse-099", full_name="Other", roll_no="2023F-BSE-099")
    other = _login(client, "2023f-bse-099")["access_token"]
    assert client.get(f"/proposals/{proposal.id}/report", headers=auth(other)).status_code == 403


def test_admin_sees_hidden_suggestions_students_do_not(
    client, db, student_user, student_token, admin_token
):
    proposal, analysis = analysed_proposal(db, student_user)
    analysis.suggestions[0].shown = False
    analysis.suggestions[0].overlaps_with = "ToothScan AI: X-ray detection"
    db.commit()
    student = client.get(f"/proposals/{proposal.id}/suggestions", headers=auth(student_token))
    admin = client.get(f"/proposals/{proposal.id}/suggestions", headers=auth(admin_token))
    assert student.json() == []
    assert len(admin.json()) == 1 and admin.json()[0]["shown"] is False


def test_student_accepts_and_modifies_a_suggestion(client, db, student_user, student_token):
    proposal, analysis = analysed_proposal(db, student_user)
    sid = analysis.suggestions[0].id
    url = f"/proposals/{proposal.id}/suggestions/{sid}"

    r = client.patch(url, json={"status": "accepted"}, headers=auth(student_token))
    assert r.status_code == 200 and r.json()["status"] == "accepted" and r.json()["decided_at"]

    r = client.patch(url, json={"status": "modified"}, headers=auth(student_token))
    assert r.status_code == 422  # modified needs the student's text

    r = client.patch(
        url,
        json={"status": "modified", "modified_text": "Cost estimate for Karachi clinics only"},
        headers=auth(student_token),
    )
    assert r.json()["status"] == "modified"
    assert r.json()["modified_text"] == "Cost estimate for Karachi clinics only"


def test_decisions_lock_after_the_final_scope(client, db, student_user, student_token):
    proposal, analysis = analysed_proposal(db, student_user)
    proposal.status = "scope_confirmed"
    db.commit()
    r = client.patch(
        f"/proposals/{proposal.id}/suggestions/{analysis.suggestions[0].id}",
        json={"status": "rejected"},
        headers=auth(student_token),
    )
    assert r.status_code == 409 and r.json()["detail"] == "suggestions_locked"


def test_admin_cannot_decide_for_students(client, db, student_user, admin_token):
    proposal, analysis = analysed_proposal(db, student_user)
    r = client.patch(
        f"/proposals/{proposal.id}/suggestions/{analysis.suggestions[0].id}",
        json={"status": "accepted"},
        headers=auth(admin_token),
    )
    assert r.status_code == 403


def test_missing_report_and_proposal(client, db, student_user, student_token):
    proposal = make_proposal(db, student_user)
    r = client.get(f"/proposals/{proposal.id}/report", headers=auth(student_token))
    assert r.status_code == 404 and r.json()["detail"] == "analysis_not_found"
    proposal.status = "analyzing"
    db.commit()
    r = client.get(f"/proposals/{proposal.id}/report", headers=auth(student_token))
    assert r.json()["detail"] == "analysis_running"
    assert client.get("/proposals/999999/report", headers=auth(student_token)).status_code == 404
    assert client.get(f"/proposals/{proposal.id}/report").status_code == 401
