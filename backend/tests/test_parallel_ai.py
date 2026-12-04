"""The Claude calls that do not need each other run at the same time. These tests prove
that this changes only the waiting time: same prompts, same inputs, same report."""

from __future__ import annotations

import threading
import time

import pytest

from app.ai.pipelines import KnowledgeBase, analyze_idea
from app.ai.providers.base import LLMError
from app.ai.providers.mock_provider import MockProvider
from tests.test_pipeline import DENTAL, FARM, LEGAL, WordEmbedder

IDEA = "Daant ki bimariyan X-ray se pehchanne wali app"


class Recorder(MockProvider):
    """Mock provider that keeps every (task, user message) and can be slow."""

    def __init__(self, delay: float = 0.0, fail_task: str | None = None):
        self.calls, self.delay, self.fail_task = [], delay, fail_task
        self.active = self.peak = 0
        self.lock = threading.Lock()

    def complete_json(self, task, system, user, output_model, effort="medium"):
        with self.lock:
            self.calls.append((task, user))
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            if self.delay and task in ("feature_comparison", "category_sdg"):
                time.sleep(self.delay)  # like waiting for Claude
            if task == self.fail_task:
                raise LLMError("answer did not match the schema")
            return super().complete_json(task, system, user, output_model, effort)
        finally:
            with self.lock:
                self.active -= 1


def analyse(monkeypatch, parallel: bool, provider: Recorder):
    monkeypatch.setenv("AI_PARALLEL", "1" if parallel else "0")
    embedder = WordEmbedder()
    kb = KnowledgeBase.build([DENTAL, LEGAL, FARM], embedder)
    return analyze_idea(IDEA, None, kb, provider, embedder)


def test_parallel_gives_exactly_the_same_report(monkeypatch):
    seq, par = Recorder(), Recorder()
    ra, rb = analyse(monkeypatch, False, seq), analyse(monkeypatch, True, par)
    assert ra.to_dict() == rb.to_dict()  # every field: profile, matches, scores, category…
    assert ra.to_dict()["similar"]  # (and the report is not empty)
    # the same questions with the same inputs were asked (only the order in time differs)
    assert sorted(seq.calls) == sorted(par.calls)
    # usage is recorded in the same order as before
    assert [u.task for u in ra.usage] == [u.task for u in rb.usage]


def test_independent_calls_overlap_and_save_time(monkeypatch):
    seq, par = Recorder(delay=0.3), Recorder(delay=0.3)
    t0 = time.monotonic()
    analyse(monkeypatch, False, seq)
    sequential = time.monotonic() - t0
    t0 = time.monotonic()
    analyse(monkeypatch, True, par)
    parallel = time.monotonic() - t0
    assert seq.peak == 1  # switched off: strictly one call at a time
    assert par.peak >= 4  # 3 comparisons + the category/SDG call together
    assert parallel < sequential / 2  # 4 x 0.3 s waits become about one


def test_suggestions_still_wait_for_the_comparisons(monkeypatch):
    par = Recorder()
    analyse(monkeypatch, True, par)
    tasks = [t for t, _ in par.calls]
    assert tasks[0] == "idea_profile" and tasks[-1] == "feature_suggestions"


@pytest.mark.parametrize("parallel", [False, True])
def test_a_failed_call_still_fails_the_analysis(monkeypatch, parallel):
    with pytest.raises(LLMError):
        analyse(monkeypatch, parallel, Recorder(fail_task="feature_comparison"))
