"""Admin review AI: same-batch duplicates, recommendation, defense questions (Postgres)."""

from __future__ import annotations

from sqlalchemy import text

from app.ai import generation, jobs
from app.ai.embeddings import MockEmbedder
from app.ai.providers.mock_provider import MockProvider
from app.models.group import Group, GroupMember
from app.models.proposal import Proposal
from app.services import review_ai_service
from tests.api.conftest import _make_user
from tests.api.test_generation import confirm_scope
from tests.api.test_reports import analysed_proposal, auth


def other_group_proposal(db, status="submitted", year=2026):
    """A second group with an analysed proposal of the same idea (mock embedder: same vector)."""
    student = _make_user(db, username="2023f-bse-097", full_name="Bilal", roll_no="2023F-BSE-097")
    group = Group(name="Team B", batch="2023F", leader_id=student.id)
    db.add(group)
    db.flush()
    db.add(GroupMember(group_id=group.id, user_id=student.id))
    proposal = Proposal(
        group_id=group.id,
        year=year,
        title="Tooth disease detector",
        project_type="product_service",
        form_data={"title": "Tooth disease detector"},
        idea_text="Dental X-ray AI",
        status="draft",
        created_by=student.id,
    )
    db.add(proposal)
    db.commit()
    jobs.analyze_proposal(db, proposal, MockProvider(), MockEmbedder())
    proposal.status = status
    db.commit()
    return proposal


def test_same_batch_duplicate_is_found_and_recommended(db, student_user):
    proposal, analysis = analysed_proposal(db, student_user)
    other = other_group_proposal(db)
    matches = review_ai_service.same_batch_matches(db, proposal, analysis)
    assert [(m.proposal_id, m.group_name) for m in matches] == [(other.id, "Team B")]
    assert matches[0].possible_duplicate
    result = review_ai_service.review_ai(db, proposal)
    assert result["recommendation"]["label"] in ("accept_with_modifications", "major_revision")
    assert any("Possible duplicate" in r for r in result["recommendation"]["reasons"])
    assert result["same_batch"][0]["title"] == "Tooth disease detector"


def test_same_batch_ignores_drafts_other_years_and_own_group(db, student_user):
    proposal, analysis = analysed_proposal(db, student_user)
    other_group_proposal(db, status="draft")
    assert review_ai_service.same_batch_matches(db, proposal, analysis) == []
    db.execute(text("UPDATE proposals SET status = 'submitted', year = 2025 WHERE id <> :p"),
               {"p": proposal.id})  # fmt: skip
    db.commit()
    assert review_ai_service.same_batch_matches(db, proposal, analysis) == []


def test_quota_uses_the_final_scope(db, student_user):
    proposal, analysis = analysed_proposal(db, student_user)
    confirm_scope(db, proposal, sdgs=(3,))
    db.execute(
        text(
            "INSERT INTO quotas (year, kind, category_id, sdg_number, max_count) VALUES "
            "(2026, 'category', 3, NULL, 1)"
        )
    )
    proposal.status = "accepted"  # its own E-Health scope now fills the only place
    db.commit()
    warnings = review_ai_service.current_quota(db, proposal, analysis)
    assert [(w.name, w.level) for w in warnings] == [("E-Health", "full")]
    assert review_ai_service.review_ai(db, proposal)["recommendation"]["label"] == "major_revision"


def test_closed_category_limit_zero_gives_major_revision(db, student_user):
    # Found live: the admin set a category's limit to 0 (closed for the year); the quota page
    # showed "Full" but the review said "no quota is full" and recommended accept.
    proposal, analysis = analysed_proposal(db, student_user)
    confirm_scope(db, proposal, sdgs=(3,))
    db.execute(
        text(
            "INSERT INTO quotas (year, kind, category_id, sdg_number, max_count) VALUES "
            "(2026, 'category', 3, NULL, 0)"
        )
    )
    proposal.status = "submitted"
    db.commit()
    warnings = review_ai_service.current_quota(db, proposal, analysis)
    assert [(w.name, w.level, w.limit) for w in warnings] == [("E-Health", "full", 0)]
    rec = review_ai_service.review_ai(db, proposal)["recommendation"]
    assert rec["label"] == "major_revision"
    assert any("closed this year" in r for r in rec["reasons"])


def test_review_ai_endpoint_is_admin_only(client, db, student_user, student_token, admin_token):
    proposal, _ = analysed_proposal(db, student_user)
    url = f"/review/proposals/{proposal.id}/ai"
    assert client.get(url, headers=auth(student_token)).status_code == 403
    r = client.get(url, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["recommendation"]["text"] and data["closest_project"] == "ToothScan AI"
    assert data["defense_questions"] == []
    assert client.get("/review/proposals/999999/ai", headers=auth(admin_token)).status_code == 404


def test_defense_questions_are_made_with_the_proposal(
    client, db, student_user, student_token, admin_token, tmp_path
):
    proposal, _ = analysed_proposal(db, student_user)
    url = f"/review/proposals/{proposal.id}/defense-questions"
    r = client.get(url, headers=auth(admin_token))
    assert r.status_code == 404 and r.json()["detail"] == "defense_questions_not_generated"

    confirm_scope(db, proposal)
    generation.generate_proposal(db, proposal, MockProvider(), student_user.id, upload_dir=tmp_path)
    db.commit()
    r = client.get(url, headers=auth(admin_token))
    assert r.status_code == 200
    questions = r.json()["questions"]
    assert questions[0]["topic"] == "originality" and questions[0]["listen_for"]
    assert client.get(url, headers=auth(student_token)).status_code == 403
    # students never get the questions through their report either
    report = client.get(f"/proposals/{proposal.id}/report", headers=auth(student_token)).json()
    assert "defense" not in str(report).lower()


def test_student_only_learns_that_a_similar_idea_exists(client, db, student_user, student_token):
    proposal, _ = analysed_proposal(db, student_user)
    url = f"/proposals/{proposal.id}/report"
    assert client.get(url, headers=auth(student_token)).json()["similar_idea_in_batch"] is False
    other_group_proposal(db)
    data = client.get(url, headers=auth(student_token)).json()
    assert data["similar_idea_in_batch"] is True
    assert "Team B" not in str(data) and "Tooth disease detector" not in str(data)
