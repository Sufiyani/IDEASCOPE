"""
Tests for jobs endpoint and worker logic.
Owner: Member 2 (Sufiyaan Imran)
"""

import pytest
from fastapi import HTTPException

from app.core.constants import JOB_STATUS_DONE, JOB_STATUS_FAILED, MAX_JOB_ATTEMPTS
from app.worker.queue import enqueue_job
from app.worker.runner import _claim_and_run


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_enqueue_job(db, student_user):
    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()
    assert job.id is not None
    assert job.status == "queued"
    assert job.type == "process_abstract"


def test_invalid_job_type(db):
    with pytest.raises(HTTPException):
        enqueue_job(db, "not_a_real_type", target_id=1)


def test_get_job_as_creator(client, db, student_user, student_token):
    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()
    r = client.get(f"/jobs/{job.id}", headers=_auth(student_token))
    assert r.status_code == 200
    assert r.json()["id"] == job.id


def test_get_job_forbidden_other_user(client, db, student_user, admin_user, student_token):
    job = enqueue_job(db, "process_abstract", target_id=1, created_by=admin_user.id)
    db.commit()
    r = client.get(f"/jobs/{job.id}", headers=_auth(student_token))
    assert r.status_code == 403


def test_get_job_admin_can_see_any(client, db, student_user, admin_token):
    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()
    r = client.get(f"/jobs/{job.id}", headers=_auth(admin_token))
    assert r.status_code == 200


def test_worker_runs_fake_handler(db, student_user, monkeypatch):
    """Patch runner module's get_handler directly so the import is replaced."""
    call_log = []

    def fake_handler(db, job):
        call_log.append(job.id)
        job.result = {"done": True}

    monkeypatch.setattr("app.worker.runner.get_handler", lambda t: fake_handler)

    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()

    processed = _claim_and_run(db)
    assert processed is True
    db.refresh(job)
    assert job.status == JOB_STATUS_DONE
    assert job.id in call_log


def test_worker_retries_then_fails(db, student_user, monkeypatch):
    fail_count = [0]

    def failing_handler(db, job):
        fail_count[0] += 1
        raise RuntimeError("simulated failure")

    monkeypatch.setattr("app.worker.runner.get_handler", lambda t: failing_handler)

    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()

    for attempt in range(1, MAX_JOB_ATTEMPTS + 1):
        processed = _claim_and_run(db)
        assert processed is True
        db.refresh(job)
        if attempt < MAX_JOB_ATTEMPTS:
            assert job.status == "queued"
        else:
            assert job.status == JOB_STATUS_FAILED

    assert fail_count[0] == MAX_JOB_ATTEMPTS


def test_worker_missing_handler_fails_immediately(db, student_user, monkeypatch):
    monkeypatch.setattr("app.worker.runner.get_handler", lambda t: None)

    job = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    db.commit()

    _claim_and_run(db)
    db.refresh(job)
    assert job.status == JOB_STATUS_FAILED
    assert job.error == "no_handler_registered"


# ── several job slots in one worker process (Member 1) ───────────────────────


def test_concurrency_setting(monkeypatch):
    from app.worker import runner

    for raw, expected in [(None, 1), ("3", 3), ("0", 1), ("99", 8), ("x", 1)]:
        if raw is None:
            monkeypatch.delenv("WORKER_CONCURRENCY", raising=False)
        else:
            monkeypatch.setenv("WORKER_CONCURRENCY", raw)
        assert runner._concurrency() == expected


def test_slots_run_jobs_at_the_same_time_and_never_twice(db, student_user, monkeypatch):
    import threading
    import time

    from app.models.job import Job
    from app.worker import runner
    from tests.api import conftest

    for n in range(6):
        enqueue_job(db, "process_abstract", target_id=n, created_by=student_user.id)
    db.commit()

    seen, lock, active, peak = [], threading.Lock(), [0], [0]

    def slow_handler(db, job):
        with lock:
            seen.append(job.target_id)
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        time.sleep(0.4)  # like waiting for Claude
        with lock:
            active[0] -= 1

    monkeypatch.setattr(runner, "get_handler", lambda job_type: slow_handler)
    monkeypatch.setattr(runner, "SessionLocal", conftest._TestSession)
    monkeypatch.setattr(runner, "POLL_INTERVAL", 0.1)
    monkeypatch.setenv("WORKER_CONCURRENCY", "3")
    monkeypatch.setattr(runner, "_running", True)

    worker = threading.Thread(target=runner.run_worker)
    started = time.monotonic()
    worker.start()
    deadline = started + 20
    while time.monotonic() < deadline:
        db.expire_all()
        if db.query(Job).filter(Job.status == JOB_STATUS_DONE).count() == 6:
            break
        time.sleep(0.1)
    elapsed = time.monotonic() - started
    runner._running = False
    worker.join(timeout=10)

    assert sorted(seen) == list(range(6))  # every job once, none twice
    assert peak[0] >= 2  # slots overlapped
    assert elapsed < 6 * 0.4  # faster than one job after another


def test_interrupted_jobs_go_back_to_the_queue(db, student_user):
    from app.models.job import Job
    from app.worker.runner import requeue_interrupted

    a = enqueue_job(db, "process_abstract", target_id=1, created_by=student_user.id)
    b = enqueue_job(db, "process_abstract", target_id=2, created_by=student_user.id)
    db.flush()
    a.status, a.attempts = "running", 1
    b.status, b.attempts = "running", MAX_JOB_ATTEMPTS
    db.commit()
    assert requeue_interrupted(db) == 2
    db.expire_all()
    assert db.get(Job, a.id).status == "queued"
    assert db.get(Job, b.id).status == JOB_STATUS_FAILED
