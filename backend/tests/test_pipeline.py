"""Tests of the full idea analysis pipeline with the mock LLM and a tiny word embedder."""

from __future__ import annotations

import json
import re

import numpy as np

from app.ai.extraction import AbstractExtraction
from app.ai.pipelines import KnowledgeBase, PastProject, QuotaContext, analyze_idea
from app.ai.providers.mock_provider import MockProvider

WORDS = [
    "dental", "x", "ray", "disease", "diseases", "detect", "diagnosis", "teeth",
    "legal", "law", "contract", "farm", "crop", "booking", "cricket",
]  # fmt: skip


class WordEmbedder:
    """Counts a few words; texts about the same topic get a high cosine."""

    def encode(self, texts):
        rows = []
        for text in texts:
            tokens = re.findall(r"[a-z]+", text.lower())
            vector = np.array([tokens.count(w) for w in WORDS], dtype=float) + 1e-3
            rows.append(vector / np.linalg.norm(vector))
        return np.vstack(rows)

    def encode_one(self, text):
        return self.encode([text])[0]


class RecordingProvider(MockProvider):
    """Mock provider that remembers the user message of every task."""

    def __init__(self):
        self.messages = {}

    def complete_json(self, task, system, user, output_model, effort="medium"):
        self.messages[task] = user
        return super().complete_json(task, system, user, output_model, effort)


def extraction(problem: str, feature: str) -> AbstractExtraction:
    data = AbstractExtraction.example().model_dump()
    data["problem"] = problem
    data["method"] = ""
    data["features"] = [
        {"name": feature, "description": feature, "evidence": feature, "is_generic": False}
    ]
    return AbstractExtraction.model_validate(data)


DENTAL = PastProject(
    "P1",
    "ToothScan AI",
    "A mobile app that gives a diagnosis of common dental diseases from x ray images of teeth.",
    extraction("Dental diseases are detected late.", "Dental x ray disease detection"),
)
LEGAL = PastProject(
    "P2",
    "Law Helper",
    "A chatbot that answers questions about contract law.",
    extraction("Legal help is costly.", "Contract law chatbot"),
)
FARM = PastProject(
    "P3",
    "Crop Watch",
    "Farm crop monitoring for farmers.",
    extraction("Crop losses on farms.", "Crop monitoring"),
)


def run(projects, quota=None):
    embedder = WordEmbedder()
    kb = KnowledgeBase.build(projects, embedder)
    provider = RecordingProvider()
    report = analyze_idea(
        "Daant ki bimariyan X-ray se pehchanne wali app", None, kb, provider, embedder, quota
    )
    return report, provider


def test_report_finds_the_similar_project_and_scores_it():
    report, _ = run([DENTAL, LEGAL, FARM])
    assert report.closest_project_id == "P1"
    assert report.similar[0].project_id == "P1"
    assert report.similar[0].comparison is not None
    assert report.similar[0].comparison.matches[0].status == "matched"  # evidence is verbatim
    assert report.score >= 40 and report.band in ("warning", "high_risk")
    assert not report.no_similar_project


def test_top_three_projects_are_always_compared():
    """Quality first: the top 3 are compared even when unrelated (they then score low)."""
    report, _ = run([DENTAL, LEGAL, FARM])
    compared = [s.project_id for s in report.similar if s.comparison]
    assert compared[0] == "P1" and sorted(compared) == ["P1", "P2", "P3"]
    assert report.closest_project_id == "P1"


def test_suggestions_only_see_really_similar_projects():
    report, provider = run([DENTAL, LEGAL, FARM])
    assert "ToothScan AI" in provider.messages["feature_suggestions"]
    assert "Law Helper" not in provider.messages["feature_suggestions"]

    report, provider = run([LEGAL, FARM])  # nothing about teeth in the knowledge base
    assert report.no_similar_project
    assert "(none: no past project is similar" in provider.messages["feature_suggestions"]


def test_quota_warning_uses_the_suggested_category_and_sdgs():
    quota = QuotaContext(
        accepted_categories={"E-Health": 9},
        accepted_sdgs={3: 20},
        category_limits={"E-Health": 10},
        sdg_limits={3: 20},
    )
    report, _ = run([DENTAL, LEGAL, FARM], quota)
    assert [(w.name, w.level) for w in report.quota_warnings] == [
        ("E-Health", "nearly_full"),
        ("SDG 3", "full"),
    ]


def test_report_is_json_ready_and_counts_every_llm_call():
    report, _ = run([DENTAL, LEGAL, FARM])
    data = json.loads(json.dumps(report.to_dict()))
    assert data["closest_project_id"] == "P1"
    assert data["classification"]["primary_category"] == "E-Health"
    tasks = [u.task for u in report.usage]
    assert tasks == [
        "idea_profile",
        *["feature_comparison"] * 3,  # the top 3 projects
        "category_sdg",
        "feature_suggestions",
    ]
    assert report.cost == 0.0  # mock calls are free
