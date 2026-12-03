"""Several batches: a project rebuilt in a later year must stay in the knowledge base."""

from __future__ import annotations

from sqlalchemy import select

from app.ingestion.excel_import import import_excel_file
from app.models.import_batch import ImportBatch
from app.models.past_project import PastProject
from tests.api.conftest import _login, _make_user

DENTAL = (
    "AI Dental X-ray Assistant",
    (
        "A mobile app that detects dental caries and gum disease from X-ray images using a "
        "convolutional neural network and shows the findings to dentists in Karachi clinics."
    ),
)
LIBRARY = (
    "Smart Library Seat Booking",
    "Students reserve library seats with QR codes; the admin sees live occupancy.",
)
CANTEEN = (
    "Campus Canteen Pre-order",
    "Students order food before the break and pick it up without waiting in line.",
)


def excel(path, rows):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Project Title", "Project Related to SDG", "Project Abstract"])
    for title, abstract in rows:
        ws.append([title, "SDG 3", abstract])
    wb.save(path)
    return path


def run_import(db, admin, path, batch):
    record = ImportBatch(file_name=str(path), batch=batch, uploaded_by=admin.id, status="queued")
    db.add(record)
    db.flush()
    result = import_excel_file(db, path, record.id, admin.id)
    db.commit()
    return result


def test_rebuilt_project_of_a_later_year_is_kept_and_flagged(db, tmp_path):
    admin = _make_user(db, username="adm", full_name="Admin", role="admin")

    # 2022F: the dental project was submitted twice (two group members) + one more project
    r1 = run_import(db, admin, excel(tmp_path / "a.xlsx", [DENTAL, DENTAL, LIBRARY]), "2022F")
    assert (r1.created, r1.duplicates, r1.earlier_matches) == (2, 1, 0)

    # 2023F: another group built the dental idea again (slightly different words),
    # plus a new project sent twice
    dental_again = (
        "AI Dental X-ray Assistant App",
        DENTAL[1].replace("Karachi clinics", "Karachi and Hyderabad clinics"),
    )
    r2 = run_import(
        db, admin, excel(tmp_path / "b.xlsx", [dental_again, CANTEEN, CANTEEN]), "2023F"
    )
    assert r2.created == 2  # the rebuilt dental project is NOT dropped
    assert r2.duplicates == 1  # canteen repeated inside 2023F
    assert r2.earlier_matches == 1

    old = db.scalar(
        select(PastProject).where(PastProject.batch == "2022F", PastProject.title == DENTAL[0])
    )
    new = db.scalar(
        select(PastProject).where(
            PastProject.batch == "2023F", PastProject.title == dental_again[0]
        )
    )
    assert new.duplicate_of_id == old.id and new.needs_review is True
    assert "2022F" in new.review_notes
    assert old.needs_review is False
    canteen = db.scalar(select(PastProject).where(PastProject.title == CANTEEN[0]))
    assert canteen.needs_review is False and canteen.duplicate_of_id is None


def test_same_file_uploaded_twice_under_another_batch_is_flagged_not_lost(db, tmp_path):
    admin = _make_user(db, username="adm", full_name="Admin", role="admin")
    path = excel(tmp_path / "a.xlsx", [DENTAL, LIBRARY])
    run_import(db, admin, path, "2022F")
    r = run_import(db, admin, path, "2023S")
    assert (r.created, r.earlier_matches) == (2, 2)  # admin sees both in the review list


def test_admin_review_list(client, db, tmp_path):
    admin = _make_user(db, username="adm", full_name="Admin", role="admin")
    token = _login(client, "adm")["access_token"]
    run_import(db, admin, excel(tmp_path / "a.xlsx", [DENTAL]), "2022F")
    run_import(db, admin, excel(tmp_path / "b.xlsx", [DENTAL, LIBRARY]), "2023F")
    r = client.get("/abstracts?needs_review=true", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert [(p["batch"], p["title"]) for p in r.json()] == [("2023F", DENTAL[0])]


def test_report_shows_the_batch_of_each_similar_project(client, db, student_user, student_token):
    from tests.api.test_reports import analysed_proposal

    proposal, _ = analysed_proposal(db, student_user)
    r = client.get(
        f"/proposals/{proposal.id}/report", headers={"Authorization": f"Bearer {student_token}"}
    )
    top = r.json()["similar_projects"][0]
    assert top["batch"] == db.get(PastProject, top["past_project_id"]).batch
