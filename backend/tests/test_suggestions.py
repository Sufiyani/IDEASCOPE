"""Tests of the feature suggestion message and overlap check (no LLM, no model download)."""

from __future__ import annotations

import numpy as np

from app.ai.comparison import CheckedMatch, ProjectComparison
from app.ai.extraction import AbstractExtraction, IdeaProfile
from app.ai.providers.mock_provider import MockProvider
from app.ai.suggestions import (
    FeatureSuggestion,
    PastProjectContext,
    build_suggestion_message,
    check_overlaps,
    suggest_features,
)


class KeywordEmbedder:
    """Fake embedder: one dimension per keyword, so overlap is easy to control."""

    WORDS = ("detect", "x-ray", "cost", "chatbot", "price")

    def encode(self, texts):
        rows = []
        for text in texts:
            vector = np.array([float(w in text.lower()) for w in self.WORDS]) + 1e-6
            rows.append(vector / np.linalg.norm(vector))
        return np.vstack(rows)


def past_project() -> PastProjectContext:
    match = CheckedMatch(
        feature_id="F1",
        feature_name="X-ray dental disease detection",
        status="matched",
        past_feature="AI dental disease detection",
        evidence="diagnosis of common dental diseases",
        reason="",
        evidence_verified=True,
        llm_status="matched",
    )
    comparison = ProjectComparison("P1", [match], "same", "", "same", "")
    return PastProjectContext("P1", "ToothScan AI", AbstractExtraction.example(), comparison)


def suggestion(title: str, description: str) -> FeatureSuggestion:
    return FeatureSuggestion(
        type="new_feature",
        title=title,
        description=description,
        reason="",
        related_feature="",
        difficulty="easy",
        resources=[],
        risk="",
    )


def test_message_shows_labels_constraints_and_past_core_features_only():
    profile = IdeaProfile.example()
    profile.constraints = ["Public datasets only"]
    message = build_suggestion_message(profile, [past_project()])
    assert "[ToothScan AI: matched]" in message
    assert "Constraints: Public datasets only" in message
    assert "X-ray dental disease detection: Finds dental diseases" in message
    assert "User login" not in message  # generic past feature is left out


def test_suggestion_close_to_existing_feature_is_hidden():
    checked = check_overlaps(
        [
            suggestion("Detect disease in X-ray", "Detect dental disease in x-ray images."),
            suggestion("Treatment cost estimate", "Estimate the cost and price of treatment."),
        ],
        [past_project()],
        KeywordEmbedder(),
    )
    assert not checked[0].shown
    assert checked[0].overlaps_with == "ToothScan AI: X-ray dental disease detection"
    assert checked[1].shown


def test_without_embedder_everything_is_shown():
    checked = check_overlaps([suggestion("Anything", "Text.")], [past_project()], None)
    assert checked[0].shown


def test_mock_suggestions_run_end_to_end():
    checked, usage = suggest_features(
        IdeaProfile.example(), [past_project()], KeywordEmbedder(), MockProvider()
    )
    assert usage.model == "mock"
    assert len(checked) == 1 and checked[0].shown
