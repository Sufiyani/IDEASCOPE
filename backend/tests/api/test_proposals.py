"""Proposals: authorization, idea file upload, analysis queue and Final Scope (Postgres)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.document import Document
from app.models.group import Group, GroupMember
from app.models.job import Job
from app.models.proposal import Proposal
from app.models.setting import Setting
from tests.api.conftest import _login, _make_user


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_group(db, leader, name="Team A") -> Group:
    group = Group(name=name, batch="2023F", leader_id=leader.id)
    db.add(group)
    db.flush()
    db.add(GroupMember(group_id=group.id, user_id=leader.id))
    db.commit()
    return group


def other_student(client, db, roll="099"):
    user = _make_user(
        db, username=f"2023f-bse-{roll}", full_name=f"Other {roll}", roll_no=f"2023F-BSE-{roll}"
    )
    return user, _login(client, user.username)["access_token"]


NEW = {
    "title": "Dental AI",
    "project_type": "product_service",
    "form_data": {"title": "Dental AI", "sdgs": [3]},
    "idea_text": "Daant ki bimariyan X-ray se pehchanne wali AI app",
}

SCOPE = {
    "primary_category_id": 3,
    "sdg_numbers": [3, 9, 3],
    "objectives": ["Detect caries from X-rays", "  "],
    "features": {
        "features": [
            {"title": "X-ray caries detection", "description": "CNN on bitewing X-rays"},
            {"title": "Clinic cost estimate", "source": "suggestion"},
        ]
    },
}


@pytest.fixture
def team(db, student_user):
    return make_group(db, student_user)


@pytest.fixture
def proposal(client, team, student_token) -> dict:
    r = client.post("/proposals", json=NEW, headers=auth(student_token))
    assert r.status_code == 201, r.text
    return r.json()


def set_status(db, proposal_id: int, status: str) -> None:
    db.get(Proposal, proposal_id).status = status
    db.commit()


# ── create / list / read ─────────────────────────────────────────────────────


def test_student_creates_for_own_group_with_year_from_settings(client, db, team, student_token):
    db.add(Setting(key="academic_year", value=2027))
    db.commit()
    r = client.post("/proposals", json={**NEW, "year": 2020}, headers=auth(student_token))
    assert r.status_code == 201, r.text
    assert r.json()["group_id"] == team.id
    assert r.json()["year"] == 2027  # system decides, not the client
    assert r.json()["status"] == "draft"


def test_create_rules(client, db, student_user, student_token, admin_token):
    assert client.post("/proposals", json=NEW, headers=auth(student_token)).json() == {
        "detail": "no_group"
    }
    team = make_group(db, student_user)
    other, _ = other_student(client, db)
    other_team = make_group(db, other, "Team B")

    r = client.post(
        "/proposals", json={**NEW, "group_id": other_team.id}, headers=auth(student_token)
    )
    assert r.status_code == 403
    assert client.post("/proposals", json=NEW, headers=auth(admin_token)).status_code == 403

    assert client.post("/proposals", json=NEW, headers=auth(student_token)).status_code == 201
    r = client.post("/proposals", json=NEW, headers=auth(student_token))
    assert r.status_code == 409 and r.json()["detail"] == "proposal_exists"

    # a disapproved proposal lets the group start again
    first = db.scalar(select(Proposal).where(Proposal.group_id == team.id))
    set_status(db, first.id, "disapproved")
    assert client.post("/proposals", json=NEW, headers=auth(student_token)).status_code == 201


def test_students_see_only_their_own_group(client, db, proposal, student_token, admin_token):
    other, other_token = other_student(client, db)
    other_team = make_group(db, other, "Team B")
    r = client.post("/proposals", json={**NEW, "title": "B idea"}, headers=auth(other_token))
    assert r.status_code == 201

    mine = client.get("/proposals", headers=auth(student_token)).json()
    assert [p["id"] for p in mine] == [proposal["id"]]
    # asking for another group's proposals gives nothing
    r = client.get(f"/proposals?group_id={other_team.id}", headers=auth(student_token))
    assert r.json() == []
    assert client.get(f"/proposals/{proposal['id']}", headers=auth(other_token)).status_code == 404

    everything = client.get("/proposals", headers=auth(admin_token)).json()
    assert len(everything) == 2
    r = client.get(f"/proposals?group_id={other_team.id}", headers=auth(admin_token))
    assert [p["title"] for p in r.json()] == ["B idea"]
    assert client.get(f"/proposals/{proposal['id']}", headers=auth(admin_token)).status_code == 200


def test_student_without_group_lists_nothing(client, db, proposal):
    _, lonely_token = other_student(client, db, "098")
    assert client.get("/proposals", headers=auth(lonely_token)).json() == []


# ── edit ─────────────────────────────────────────────────────────────────────


def test_status_cannot_be_set_by_patch(client, proposal, student_token):
    r = client.patch(
        f"/proposals/{proposal['id']}", json={"status": "accepted"}, headers=auth(student_token)
    )
    assert r.status_code == 422


def test_editing_an_analysed_idea_needs_a_new_analysis(client, db, proposal, student_token):
    set_status(db, proposal["id"], "analyzed")
    r = client.patch(
        f"/proposals/{proposal['id']}",
        json={"idea_text": "Updated idea text"},
        headers=auth(student_token),
    )
    assert r.status_code == 200
    assert r.json()["idea_text"] == "Updated idea text" and r.json()["status"] == "draft"


def test_edit_permissions_and_lock(client, db, proposal, student_token, admin_token):
    url = f"/proposals/{proposal['id']}"
    assert client.patch(url, json={"title": "X"}, headers=auth(admin_token)).status_code == 403
    _, other_token = other_student(client, db)
    assert client.patch(url, json={"title": "X"}, headers=auth(other_token)).status_code == 404
    set_status(db, proposal["id"], "submitted")
    r = client.patch(url, json={"title": "X"}, headers=auth(student_token))
    assert r.status_code == 409 and r.json()["detail"] == "proposal_locked"


# ── analyze ──────────────────────────────────────────────────────────────────


def test_analyze_queues_one_job(client, db, proposal, student_user, student_token, admin_token):
    url = f"/proposals/{proposal['id']}/analyze"
    assert client.post(url, headers=auth(admin_token)).status_code == 403
    r = client.post(url, headers=auth(student_token))
    assert r.status_code == 200 and r.json()["status"] == "analyzing"
    job = db.scalar(select(Job).where(Job.type == "analyze_proposal"))
    assert job.target_id == proposal["id"] and job.created_by == student_user.id
    r = client.post(url, headers=auth(student_token))
    assert r.status_code == 409 and r.json()["detail"] == "analysis_running"


# ── idea file upload ─────────────────────────────────────────────────────────


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    return tmp_path


IDEA_FILE = (
    b"Roman Urdu idea: daant ki AI app jo X-ray dekh kar bimari batati hai. "
    b"Patient app pe photo upload karega aur doctor ko report milegi foran."
)


def upload(client, pid, token, name="idea.txt", data=IDEA_FILE):
    return client.post(
        f"/proposals/{pid}/documents",
        files={"file": (name, data, "application/octet-stream")},
        headers=auth(token),
    )


def test_uploaded_report_is_kept_whole_and_the_form_is_untouched(
    client, db, proposal, student_token, uploads
):
    """Uploading is the other way to give the idea: no form field is filled from it."""
    before = db.get(Proposal, proposal["id"])
    before.form_data = {"category": "E-Health", "problem": "Form problem"}
    db.commit()
    r = upload(client, proposal["id"], student_token)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["document"]["type"] == "idea_file" and body["document"]["version"] == 1
    assert body["document"]["format"] == "txt"
    assert body["extracted_words"] == len(IDEA_FILE.split())
    assert "file_path" not in body["document"]  # server paths stay private
    assert "filled_fields" not in body

    db.expire_all()
    p = db.get(Proposal, proposal["id"])
    assert p.input_mode == "upload" and p.report_text == IDEA_FILE.decode()
    assert p.idea_text == proposal["idea_text"]  # the form's idea box is not overwritten
    assert p.form_data == {"category": "E-Health", "problem": "Form problem"}
    assert p.idea_document_id == body["document"]["id"]
    doc = db.get(Document, p.idea_document_id)
    assert doc.file_path.startswith(str(uploads / "ideas" / str(p.id) / "v1"))

    r = upload(client, proposal["id"], student_token, name="../../v2 idea.txt")
    assert r.json()["document"]["version"] == 2
    doc = db.get(Document, r.json()["document"]["id"])
    assert "/v2/" in doc.file_path and ".." not in doc.file_path

    r = client.get(f"/proposals/{proposal['id']}", headers=auth(student_token))
    assert r.json()["input_mode"] == "upload"
    assert r.json()["report_words"] == len(IDEA_FILE.split())
    assert "report_text" not in r.json()  # the long text is never sent back to the page


def test_docx_upload(client, db, proposal, student_token, uploads, tmp_path):
    from docx import Document as Docx

    path = tmp_path / "idea.docx"
    d = Docx()
    d.add_paragraph("Smart attendance with face recognition for university classes. " * 4)
    d.save(path)
    r = upload(client, proposal["id"], student_token, name="idea.docx", data=path.read_bytes())
    assert r.status_code == 201, r.text
    db.expire_all()
    assert "face recognition" in db.get(Proposal, proposal["id"]).report_text


def test_a_long_report_is_kept_whole_up_to_the_limit(
    client, db, proposal, student_token, uploads, monkeypatch
):
    """About 120 pages are read whole; a longer file is refused, never cut silently."""
    from app.services import proposal_service

    monkeypatch.setattr(proposal_service, "REPORT_MAX_CHARS", 5_000)
    report = ("Section. " + "The system grades viva answers. " * 120 + "LAST LINE").encode()
    assert len(report) < 5_000
    assert upload(client, proposal["id"], student_token, data=report).status_code == 201
    db.expire_all()
    assert db.get(Proposal, proposal["id"]).report_text.endswith("LAST LINE")

    r = upload(client, proposal["id"], student_token, data=report * 2)
    assert r.status_code == 422 and r.json()["detail"] == "report_too_long"


def test_switching_the_input_mode(client, db, proposal, student_token, uploads):
    pid = proposal["id"]
    url = f"/proposals/{pid}/analyze"
    p = db.get(Proposal, pid)
    p.input_mode, p.status = "upload", "draft"
    db.commit()
    r = client.post(url, headers=auth(student_token))
    assert r.status_code == 409 and r.json()["detail"] == "report_missing"  # no file yet

    db.get(Proposal, pid).status = "analyzed"
    db.commit()
    r = client.patch(f"/proposals/{pid}", json={"input_mode": "form"}, headers=auth(student_token))
    assert r.json()["input_mode"] == "form"
    assert r.json()["status"] == "draft"  # the report no longer matches the chosen input
    r = client.patch(f"/proposals/{pid}", json={"input_mode": "pdf"}, headers=auth(student_token))
    assert r.status_code == 422
    assert client.post(url, headers=auth(student_token)).status_code == 200  # form has text


def test_upload_rules(client, db, proposal, student_token, admin_token, uploads, monkeypatch):
    pid = proposal["id"]
    assert upload(client, pid, student_token, name="idea.exe").status_code == 415
    assert upload(client, pid, student_token, data=b"").status_code == 422
    r = upload(client, pid, student_token, data=b"   \n ")
    assert r.status_code == 422 and r.json()["detail"] == "no_text_found"
    # a scanned PDF gives only a page number or two: there is no text to analyse
    r = upload(client, pid, student_token, data=b"Page 1  Page 2")
    assert r.status_code == 422 and r.json()["detail"] == "no_text_found"
    assert upload(client, pid, admin_token).status_code == 403
    _, other_token = other_student(client, db)
    assert upload(client, pid, other_token).status_code == 404
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    big = b"a " * (600 * 1024)
    assert upload(client, pid, student_token, data=big).status_code == 413
    assert db.scalar(select(Document.id)) is None  # nothing saved by failed uploads
    assert not [p for p in uploads.rglob("*") if p.is_file()]  # and no files left behind
    db.expire_all()
    assert db.get(Proposal, pid).input_mode == "form"  # failed uploads change nothing


# ── Final Scope ──────────────────────────────────────────────────────────────


def test_final_scope_needs_the_analysis(client, proposal, student_token):
    r = client.post(
        f"/proposals/{proposal['id']}/final-scope", json=SCOPE, headers=auth(student_token)
    )
    assert r.status_code == 409 and r.json()["detail"] == "analysis_required"


def test_final_scope_saved_with_sdgs_objectives_and_version(
    client, db, proposal, student_user, student_token, admin_token
):
    set_status(db, proposal["id"], "analyzed")
    url = f"/proposals/{proposal['id']}/final-scope"
    r = client.post(url, json=SCOPE, headers=auth(student_token))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["sdg_numbers"] == [3, 9]
    assert body["objectives"] == ["Detect caries from X-rays"]
    assert body["version"] == 1 and body["is_current"] is True
    assert body["confirmed_by"] == student_user.id
    assert body["features"]["features"][0] == {
        "title": "X-ray caries detection",
        "description": "CNN on bitewing X-rays",
        "source": "student",
    }
    db.expire_all()
    assert db.get(Proposal, proposal["id"]).status == "scope_confirmed"

    # the group may change it before generating: same row, version 2
    changed = {**SCOPE, "sdg_numbers": [3], "secondary_category_id": 1}
    r = client.post(url, json=changed, headers=auth(student_token))
    assert r.status_code == 201
    assert r.json()["version"] == 2 and r.json()["sdg_numbers"] == [3]
    assert r.json()["id"] == body["id"]

    assert client.get(url, headers=auth(admin_token)).json()["version"] == 2
    assert client.post(url, json=SCOPE, headers=auth(admin_token)).status_code == 403
    _, other_token = other_student(client, db)
    assert client.get(url, headers=auth(other_token)).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"features": {"features": []}},
        {"features": ["just a string"]},
        {"features": {"features": [{"title": "A"}, {"title": "a"}]}},
        {"features": {"features": [{"title": "A", "source": "ai"}]}},
        {"sdg_numbers": []},
        {"sdg_numbers": [18]},
        {"secondary_category_id": 3},
        {"objectives": [f"Objective {n}" for n in range(21)]},
        {"features": {"features": [{"title": f"Feature {n}"} for n in range(31)]}},
    ],
)
def test_final_scope_shape_is_validated(client, db, proposal, student_token, change):
    set_status(db, proposal["id"], "analyzed")
    r = client.post(
        f"/proposals/{proposal['id']}/final-scope",
        json={**SCOPE, **change},
        headers=auth(student_token),
    )
    assert r.status_code == 422, r.text


def test_a_whole_report_fits_the_final_scope(client, db, proposal, student_token):
    """A real report had 21 features and 12 objectives: that must save without an error."""
    set_status(db, proposal["id"], "analyzed")
    scope = {
        **SCOPE,
        "objectives": [f"Objective {n}" for n in range(20)],
        "features": {"features": [{"title": f"Feature {n}"} for n in range(30)]},
    }
    r = client.post(
        f"/proposals/{proposal['id']}/final-scope", json=scope, headers=auth(student_token)
    )
    assert r.status_code == 201, r.text


def test_final_scope_unknown_category(client, db, proposal, student_token):
    set_status(db, proposal["id"], "analyzed")
    r = client.post(
        f"/proposals/{proposal['id']}/final-scope",
        json={**SCOPE, "primary_category_id": 99},
        headers=auth(student_token),
    )
    assert r.status_code == 422 and r.json()["detail"] == "unknown_category"


def test_generation_reads_the_saved_scope(client, db, proposal, student_token):
    from app.ai.generation import scope_features, scope_objectives
    from app.models.final_scope import FinalScope

    set_status(db, proposal["id"], "analyzed")
    client.post(f"/proposals/{proposal['id']}/final-scope", json=SCOPE, headers=auth(student_token))
    scope = db.scalar(select(FinalScope))
    features = scope_features(scope.features)
    assert [f.title for f in features] == ["X-ray caries detection", "Clinic cost estimate"]
    assert features[1].distinctive is True  # accepted suggestion
    assert scope_objectives(scope.objectives) == ["Detect caries from X-rays"]
    assert sorted(s.number for s in scope.sdgs) == [3, 9]


# ── documents: list and download (generated proposals, idea files) ──────────


def add_generated(db, proposal_id, group_id, user_id, folder, version=1):
    rows = []
    for fmt in ("docx", "pdf"):
        path = (
            folder / "proposals" / str(proposal_id) / f"v{version}" / f"Dental_AI_v{version}.{fmt}"
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"{fmt} content v{version}".encode())
        doc = Document(
            group_id=group_id,
            proposal_id=proposal_id,
            type="proposal",
            version=version,
            format=fmt,
            file_path=str(path),
            file_name=path.name,
            size_bytes=path.stat().st_size,
            created_by=user_id,
        )
        db.add(doc)
        rows.append(doc)
    db.commit()
    return rows


def test_members_list_and_download_generated_versions(
    client, db, proposal, student_user, student_token, admin_token, uploads
):
    add_generated(db, proposal["id"], proposal["group_id"], student_user.id, uploads, 1)
    add_generated(db, proposal["id"], proposal["group_id"], student_user.id, uploads, 2)
    r = client.get(f"/proposals/{proposal['id']}/documents", headers=auth(student_token))
    assert r.status_code == 200
    docs = r.json()
    assert [(d["version"], d["format"]) for d in docs][:2] == [(2, "docx"), (2, "pdf")]
    assert all("file_path" not in d for d in docs)

    pdf = next(d for d in docs if d["version"] == 2 and d["format"] == "pdf")
    r = client.get(f"/documents/{pdf['id']}/download", headers=auth(student_token))
    assert r.status_code == 200 and r.content == b"pdf content v2"
    assert r.headers["content-type"] == "application/pdf"
    assert "Dental_AI_v2.pdf" in r.headers["content-disposition"]
    assert (
        client.get(f"/documents/{pdf['id']}/download", headers=auth(admin_token)).status_code == 200
    )


def test_other_groups_cannot_list_or_download(client, db, proposal, student_user, uploads):
    docs = add_generated(db, proposal["id"], proposal["group_id"], student_user.id, uploads)
    _, other_token = other_student(client, db)
    h = auth(other_token)
    assert client.get(f"/proposals/{proposal['id']}/documents", headers=h).status_code == 404
    assert client.get(f"/documents/{docs[0].id}/download", headers=h).status_code == 404
    assert client.get("/documents/99999/download", headers=h).status_code == 404


def test_only_files_inside_the_upload_folder_are_served(
    client, db, proposal, student_user, student_token, uploads, tmp_path_factory
):
    outside = tmp_path_factory.mktemp("elsewhere") / "secret.txt"
    outside.write_text("not for download")
    doc = Document(
        group_id=proposal["group_id"],
        proposal_id=proposal["id"],
        type="proposal",
        version=1,
        format="txt",
        file_path=str(outside),
        file_name="secret.txt",
        size_bytes=10,
        created_by=student_user.id,
    )
    db.add(doc)
    db.commit()
    r = client.get(f"/documents/{doc.id}/download", headers=auth(student_token))
    assert r.status_code == 404 and r.json()["detail"] == "file_missing"


def test_uploaded_idea_file_is_listed(client, proposal, student_token, uploads):
    upload(client, proposal["id"], student_token)
    docs = client.get(f"/proposals/{proposal['id']}/documents", headers=auth(student_token)).json()
    assert [d["type"] for d in docs] == ["idea_file"]
