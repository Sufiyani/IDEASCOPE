"""Quota status, admin-only routes, reprocess job and default settings (Postgres)."""

from __future__ import annotations

from sqlalchemy import select

from app.models.final_scope import FinalScope
from app.models.job import Job
from app.models.past_project import PastProject
from app.models.proposal import Proposal
from app.models.quota import Quota
from app.models.sdg import SDG
from app.models.setting import Setting
from tests.api.test_proposals import auth, make_group, other_student


def accepted_proposal(db, student, group, category_id, sdgs, status="accepted", year=2026):
    proposal = Proposal(
        group_id=group.id,
        year=year,
        title="Idea",
        form_data={},
        status=status,
        created_by=student.id,
    )
    db.add(proposal)
    db.flush()
    scope = FinalScope(proposal_id=proposal.id, primary_category_id=category_id, features={})
    scope.sdgs = list(db.scalars(select(SDG).where(SDG.number.in_(sdgs))))
    db.add(scope)
    db.commit()
    return proposal


def test_quota_status_counts_accepted_scopes(client, db, student_user, student_token):
    db.add_all(
        [
            Quota(year=2026, kind="category", category_id=3, max_count=2),
            Quota(year=2026, kind="category", category_id=1, max_count=5),
            Quota(year=2026, kind="sdg", sdg_number=3, max_count=1),
            Quota(year=2025, kind="sdg", sdg_number=4, max_count=1),
        ]
    )
    db.commit()
    a = make_group(db, student_user, "A")
    other, _ = other_student(client, db, "097")
    b = make_group(db, other, "B")
    third, _ = other_student(client, db, "096")
    c = make_group(db, third, "C")
    make_group(db, other_student(client, db, "095")[0], "D")  # no proposal
    accepted_proposal(db, student_user, a, 3, [3, 9])
    accepted_proposal(db, other, b, 3, [9], status="accepted_with_modifications")
    accepted_proposal(db, third, c, 3, [3], status="analyzed")  # not accepted: not counted

    r = client.get("/quotas/status?year=2026", headers=auth(student_token))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["summary"] == {
        "groups": 4,
        "accepted": 2,
        "in_progress": 1,
        "disapproved": 0,
        "no_proposal": 1,
    }
    cats = {row["category_id"]: row for row in data["categories"]}
    assert len(cats) == 12
    assert (cats[3]["used"], cats[3]["limit"], cats[3]["remaining"]) == (2, 2, 0)
    assert cats[3]["level"] == "full"
    assert cats[1]["level"] == "ok" and cats[1]["used"] == 0
    assert cats[2]["level"] == "no_limit" and cats[2]["remaining"] is None
    sdgs = {row["sdg_number"]: row for row in data["sdgs"]}
    assert len(sdgs) == 17
    assert sdgs[3]["used"] == 1 and sdgs[3]["level"] == "full"
    assert sdgs[9]["used"] == 2 and sdgs[9]["level"] == "no_limit"
    assert sdgs[4]["level"] == "no_limit"  # 2025 quota does not apply to 2026


def test_quota_status_defaults_to_the_academic_year(client, db, student_token):
    db.add(Setting(key="academic_year", value=2031))
    db.commit()
    assert client.get("/quotas/status", headers=auth(student_token)).json()["year"] == 2031


def test_near_full_level(client, db, student_user, student_token):
    db.add(Quota(year=2026, kind="category", category_id=3, max_count=5))
    db.commit()
    for i in range(4):
        user, _ = other_student(client, db, f"08{i}")
        accepted_proposal(db, user, make_group(db, user, f"G{i}"), 3, [3])
    row = client.get("/quotas/status?year=2026", headers=auth(student_token)).json()
    cat = next(c for c in row["categories"] if c["category_id"] == 3)
    assert cat["used"] == 4 and cat["level"] == "near_full" and cat["remaining"] == 1


def make_project(db) -> PastProject:
    project = PastProject(
        title="Old project",
        abstract="An old abstract about dental X-rays",
        batch="2022F",
        content_hash="h1",
        abstract_words=6,
        status="processed",
    )
    db.add(project)
    db.commit()
    return project


def test_students_cannot_change_past_projects_or_settings(client, db, student_token):
    project = make_project(db)
    h = auth(student_token)
    assert (
        client.patch(f"/abstracts/{project.id}", json={"title": "x"}, headers=h).status_code == 403
    )
    assert client.delete(f"/abstracts/{project.id}", headers=h).status_code == 403
    assert client.post(f"/abstracts/{project.id}/reprocess", headers=h).status_code == 403
    assert client.put("/settings/max_group_size", json={"value": 9}, headers=h).status_code == 403
    assert client.get(f"/abstracts/{project.id}", headers=h).status_code == 200  # reading is fine


def test_reprocess_queues_the_ai_job_once(client, db, admin_user, admin_token):
    project = make_project(db)
    url = f"/abstracts/{project.id}/reprocess"
    r = client.post(url, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["status"] == "pending"
    job = db.scalar(select(Job).where(Job.type == "process_abstract"))
    assert job.target_id == project.id and job.created_by == admin_user.id
    assert client.post(url, headers=auth(admin_token)).status_code == 409
    assert client.post("/abstracts/9999/reprocess", headers=auth(admin_token)).status_code == 404


def test_admin_changes_a_setting(client, admin_token):
    r = client.put("/settings/max_group_size", json={"value": 3}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["value"] == 3


def test_default_settings_never_overwrite(db):
    from scripts.setup_initial_data import seed_default_settings

    db.add(Setting(key="max_group_size", value=3))
    db.commit()
    seed_default_settings(db)
    seed_default_settings(db)  # idempotent
    values = {s.key: s.value for s in db.scalars(select(Setting))}
    assert values["max_group_size"] == 3
    assert {"academic_year", "dedupe_threshold", "fyp_milestones"} <= set(values)
    assert values["fyp_milestones"][0] == {"name": "Proposal Defense", "week": 3}
