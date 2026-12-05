"""
IdeaScope – Background job runner.
Owner: Member 2 (Sufiyaan Imran)

Run as: python -m app.worker.runner
"""

from __future__ import annotations

import logging
import os
import signal
import threading
import time
import traceback
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import (
    JOB_STATUS_DONE,
    JOB_STATUS_FAILED,
    JOB_STATUS_RUNNING,
    MAX_JOB_ATTEMPTS,
)
from app.core.database import SessionLocal
from app.models.job import Job
from app.worker.registry import get_handler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("ideascope.worker")

POLL_INTERVAL = 2  # seconds
_running = True


def _concurrency() -> int:
    """Jobs run at the same time in this one process (WORKER_CONCURRENCY, 1-8).

    Threads, not extra processes: the BGE-M3 model is loaded once and shared. Most of a
    job's time is spent waiting for Claude, so a few threads cut the queue time a lot.
    """
    try:
        return max(1, min(8, int(os.getenv("WORKER_CONCURRENCY", "1"))))
    except ValueError:
        return 1


def _now() -> datetime:
    return datetime.now(UTC)


def _handle_sigterm(signum, frame):
    global _running
    logger.info("SIGTERM received – shutting down after the running jobs")
    _running = False


signal.signal(signal.SIGTERM, _handle_sigterm)


def _claim_and_run(db: Session) -> bool:
    """Claim one queued job and run it. Returns True if a job was processed."""
    # SELECT ... FOR UPDATE SKIP LOCKED – only one worker claims each job
    job = db.scalar(
        select(Job)
        .where(Job.status == "queued")
        .order_by(Job.id)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if job is None:
        return False

    job.status = JOB_STATUS_RUNNING
    job.started_at = _now()
    job.attempts = (job.attempts or 0) + 1
    job.progress = 0
    db.commit()

    logger.info("Running job %d type=%s attempt=%d", job.id, job.type, job.attempts)

    handler = get_handler(job.type)
    if handler is None:
        job.status = JOB_STATUS_FAILED
        job.error = "no_handler_registered"
        job.finished_at = _now()
        db.commit()
        logger.warning("No handler for job type '%s' (job %d)", job.type, job.id)
        return True

    try:
        handler(db, job)
        db.refresh(job)
        job.status = JOB_STATUS_DONE
        job.progress = 100
        job.finished_at = _now()
        db.commit()
        logger.info("Job %d done", job.id)
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        # Re-fetch after rollback
        job = db.get(Job, job.id)
        if job is None:
            return True

        error_text = traceback.format_exc()
        logger.error("Job %d failed: %s", job.id, exc)

        if job.attempts < MAX_JOB_ATTEMPTS:
            job.status = "queued"  # retry
            job.error = error_text[:2000]
        else:
            job.status = JOB_STATUS_FAILED
            job.error = error_text[:2000]
            job.finished_at = _now()

        db.commit()

    return True


def _loop() -> None:
    """One job slot: claim a queued job, run it, repeat (SKIP LOCKED keeps slots apart)."""
    while _running:
        processed = False
        db = SessionLocal()
        try:
            processed = _claim_and_run(db)
        except Exception:
            logger.exception("Unexpected error in worker loop")
        finally:
            db.close()

        if not processed:
            time.sleep(POLL_INTERVAL)


def requeue_interrupted(db: Session) -> int:
    """Jobs left 'running' by a stopped worker go back to the queue (or fail when out
    of attempts). Safe because production runs exactly one worker process."""
    stuck = list(db.scalars(select(Job).where(Job.status == JOB_STATUS_RUNNING)))
    for job in stuck:
        if (job.attempts or 0) < MAX_JOB_ATTEMPTS:
            job.status = "queued"
        else:
            job.status = JOB_STATUS_FAILED
            job.finished_at = _now()
        job.error = "interrupted: the worker stopped while this job was running"
    db.commit()
    return len(stuck)


def warm_up() -> None:
    """Load the embedding model when the worker starts, so the first student after a
    restart does not wait for it (it would otherwise load on the first analysis)."""
    if os.getenv("WORKER_WARMUP", "1").strip().lower() in ("0", "false", "no", "off"):
        return
    try:
        from app.ai.embeddings import get_embedder

        started = time.monotonic()
        get_embedder().encode_one("warm up")
        logger.info("Embedding model ready (%.1fs)", time.monotonic() - started)
    except Exception:
        logger.exception("Embedding model warm-up failed; it will load on first use")


def run_worker() -> None:
    slots = _concurrency()
    warm_up()
    db = SessionLocal()
    try:
        if n := requeue_interrupted(db):
            logger.warning("Re-queued %d job(s) interrupted by the last shutdown", n)
    except Exception:
        logger.exception("Could not re-queue interrupted jobs")
    finally:
        db.close()
    logger.info("IdeaScope worker started (%d job slot(s), poll every %ds)", slots, POLL_INTERVAL)
    if slots == 1:
        _loop()
    else:
        threads = [
            threading.Thread(target=_loop, name=f"job-slot-{n + 1}", daemon=False)
            for n in range(slots)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    logger.info("Worker stopped cleanly")


if __name__ == "__main__":
    run_worker()
