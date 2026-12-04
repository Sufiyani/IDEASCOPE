"""Submit, committee decision, correction, history, review queue and quota counts."""

from __future__ import annotations

from sqlalchemy import select

from app.models.audit_log import AuditLog
from app.models.decision import Decision
from app.models.document import Document
from app.models.proposal import Proposal
from app.models.quota import Quota
from tests.api.conftest import _login, _make_user
from tests.api.test_generation import confirm_scope
from tests.api.test_reports import analysed_proposal, auth


def generated_proposal(db, student, version=1):
    proposal, _ = analysed_proposal(db, student)
    confirm_scope(db, proposal)
    for v in range(1, version + 1):
        db.add(
            Document(
                group_id=proposal.group_id,
                proposal_id=proposal.id,
                type="proposal",
                version=v,
                format="pdf",
                file_path=f"/tmp/p{proposal.id}_v{v}.pdf",
                file_name=f"p_v{v}.pdf",
                size_bytes=10,
                created_by=student.id,
            )
        )
    proposal.status = "generated"
    db.commit()
    return proposal


def submit(client, pid, token):
    return client.post(f"/proposals/{pid}/submit", headers=auth(token))


def decide(client, pid, token, decision="accepted", comments="", conditions=None):
    body = {"decision": decision, "comments": comments, "conditions": conditions or []}
    return client.post(f"/review/proposals/{pid}/decision", json=body, headers=auth(token))


# ── submit ───────────────────────────────────────────────────────────────────


def test_submit_the_newest_generated_version(client, db, student_user, student_token):
    p = generated_proposal(db, student_user, version=2)
    r = submit(client, p.id, student_token)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "submitted" and r.json()["submitted_version"] == 2
    assert r.json()["submitted_at"]
    assert submit(client, p.id, student_token).json()["detail"] == "already_submitted"
    # locked: no editing, no new analysis, no new generation, no new Final Scope
    assert (
        client.patch(
            f"/proposals/{p.id}", json={"title": "x"}, headers=auth(student_token)
        ).status_code
        == 409
    )
    assert client.post(f"/proposals/{p.id}/analyze", headers=auth(student_token)).status_code == 409
    assert (
        client.post(f"/proposals/{p.id}/generate", headers=auth(student_token)).status_code == 409
    )


def test_only_a_generated_proposal_by_its_group(
    client, db, student_user, student_token, admin_token
):
    proposal, _ = analysed_proposal(db, student_user)
    assert submit(client, proposal.id, student_token).json()["detail"] == "generate_first"
    p = generated_proposal(
        db, _make_user(db, username="2023f-bse-010", full_name="A", roll_no="2023F-BSE-010")
    )
    assert submit(client, p.id, admin_token).status_code == 403
    assert submit(client, p.id, student_token).status_code == 404  # another group


# ── decision ─────────────────────────────────────────────────────────────────


def test_admin_records_the_decision_and_the_group_sees_it(
    client, db, student_user, student_token, admin_token
):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    assert client.get(f"/proposals/{p.id}/decision", headers=auth(student_token)).status_code == 404

    r = decide(
        client, p.id, admin_token, "accepted_with_modifications", "Good idea.", ["Add Urdu support"]
    )
    assert r.status_code == 201, r.text
    assert r.json()["version_reviewed"] == 1 and r.json()["is_current"] is True
    db.expire_all()
    assert db.get(Proposal, p.id).status == "accepted_with_modifications"

    seen = client.get(f"/proposals/{p.id}/decision", headers=auth(student_token)).json()
    assert seen["decision"] == "accepted_with_modifications"
    assert seen["conditions"] == ["Add Urdu support"] and "decided_by" not in seen
    assert db.scalar(select(AuditLog).where(AuditLog.action == "decision.recorded"))


def test_decision_rules(client, db, student_user, student_token, admin_token):
    p = generated_proposal(db, student_user)
    assert decide(client, p.id, admin_token).json()["detail"] == "not_submitted"
    submit(client, p.id, student_token)
    assert decide(client, p.id, admin_token, "major_revision").status_code == 422  # comments needed
    assert decide(client, p.id, admin_token, "rejected", "x").status_code == 422  # not an option
    assert decide(client, p.id, student_token, "accepted").status_code == 403
    assert decide(client, p.id, admin_token, "accepted").status_code == 201
    assert decide(client, p.id, admin_token, "accepted").json()["detail"] == "not_submitted"


def test_correction_needs_a_reason_and_keeps_the_history(
    client, db, student_user, student_token, admin_token
):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    decide(client, p.id, admin_token, "disapproved", "Already built in 2022.")
    url = f"/review/proposals/{p.id}/decision"
    body = {"decision": "major_revision", "comments": "Differentiate from the 2022 project."}
    assert client.patch(url, json=body, headers=auth(admin_token)).status_code == 422  # no reason
    r = client.patch(
        url, json={**body, "reason": "Committee re-discussed it"}, headers=auth(admin_token)
    )
    assert r.status_code == 200, r.text
    assert r.json()["corrects_id"] and r.json()["reason"] == "Committee re-discussed it"

    hist = client.get(f"/review/proposals/{p.id}/decisions", headers=auth(admin_token)).json()
    assert [(d["decision"], d["is_current"]) for d in hist] == [
        ("major_revision", True),
        ("disapproved", False),
    ]
    db.expire_all()
    assert db.get(Proposal, p.id).status == "major_revision"
    assert (
        db.scalar(select(AuditLog).where(AuditLog.action == "decision.corrected")).details["from"]
        == "disapproved"
    )
    assert (
        client.get(f"/review/proposals/{p.id}/decisions", headers=auth(student_token)).status_code
        == 403
    )


def test_major_revision_round_trip(client, db, student_user, student_token, admin_token):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    decide(client, p.id, admin_token, "major_revision", "Narrow the scope.")
    # the group may change the idea again
    r = client.patch(
        f"/proposals/{p.id}", json={"idea_text": "Narrower idea"}, headers=auth(student_token)
    )
    assert r.status_code == 200
    # a correction is no longer possible once the group has acted on the decision
    db.expire_all()
    proposal = db.get(Proposal, p.id)
    proposal.status = "generated"  # (regenerated after a new analysis and Final Scope)
    db.add(
        Document(
            group_id=p.group_id,
            proposal_id=p.id,
            type="proposal",
            version=2,
            format="pdf",
            file_path="/tmp/x.pdf",
            file_name="p_v2.pdf",
            size_bytes=1,
            created_by=student_user.id,
        )
    )
    db.commit()
    corr = {"decision": "accepted", "comments": "", "reason": "changed our mind"}
    assert (
        client.patch(
            f"/review/proposals/{p.id}/decision", json=corr, headers=auth(admin_token)
        ).json()["detail"]
        == "proposal_changed_since_decision"
    )
    # second round
    assert submit(client, p.id, student_token).json()["submitted_version"] == 2
    r = decide(client, p.id, admin_token, "accepted")
    assert r.json()["version_reviewed"] == 2
    rows = db.scalars(select(Decision).where(Decision.proposal_id == p.id)).all()
    assert sorted((d.decision, d.is_current) for d in rows) == [
        ("accepted", True),
        ("major_revision", False),
    ]


def test_queue_and_quota_follow_the_decision(client, db, student_user, student_token, admin_token):
    db.add(Quota(year=2026, kind="category", category_id=3, max_count=1))
    db.commit()
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    q = client.get("/review/queue", headers=auth(admin_token)).json()
    row = next(r for r in q if r["proposal_id"] == p.id)
    assert row["status"] == "submitted" and row["primary_category"] == "E-Health"
    assert row["band"] and row["recommendation"] and row["sdgs"] == [3]
    assert client.get("/review/queue", headers=auth(student_token)).status_code == 403

    def ehealth():
        cats = client.get("/quotas/status?year=2026", headers=auth(admin_token)).json()[
            "categories"
        ]
        return next(c for c in cats if c["category_id"] == 3)

    assert ehealth()["used"] == 0
    decide(client, p.id, admin_token, "accepted")
    assert ehealth()["used"] == 1 and ehealth()["level"] == "full"
    client.patch(
        f"/review/proposals/{p.id}/decision",
        json={"decision": "major_revision", "comments": "Rework", "reason": "Quota mistake"},
        headers=auth(admin_token),
    )
    assert ehealth()["used"] == 0  # the correction moves the count back
    waiting = client.get("/review/queue?status_filter=submitted", headers=auth(admin_token)).json()
    assert waiting == []


def test_other_students_cannot_see_the_decision(
    client, db, student_user, student_token, admin_token
):
    p = generated_proposal(db, student_user)
    submit(client, p.id, student_token)
    decide(client, p.id, admin_token, "accepted")
    _make_user(db, username="2023f-bse-077", full_name="O", roll_no="2023F-BSE-077")
    other = _login(client, "2023f-bse-077")["access_token"]
    assert client.get(f"/proposals/{p.id}/decision", headers=auth(other)).status_code == 404
