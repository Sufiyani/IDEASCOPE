"""Tests of the feature comparison checks and the similarity score (no LLM, no network)."""

from __future__ import annotations

import pytest

from app.ai.comparison import (
    FeatureComparison,
    FeatureMatch,
    check_comparison,
    compare_with_project,
    core_features,
    evidence_in_abstract,
)
from app.ai.extraction import IdeaFeature, IdeaProfile
from app.ai.providers.mock_provider import MockProvider
from app.ai.scoring import band_for, rescale_cosine, score_idea, score_project

ABSTRACT = (
    "ToothScan is a mobile app where patients send periapical X-ray images. "
    "A deep learning model gives a quick diagnosis of common dental diseases. "
    "Users can log in and pay online."
)
FEATURES = [
    ("F1", "Dental X-ray disease detection", "Detects dental diseases in X-rays."),
    ("F2", "Appointment booking", "Books dentist appointments."),
]


def answer(*matches: FeatureMatch, users="same", data="same") -> FeatureComparison:
    return FeatureComparison(
        matches=list(matches),
        users_domain=users,
        users_domain_reason="",
        data=data,
        data_reason="",
    )


def match(fid: str, status: str, evidence: str = "") -> FeatureMatch:
    return FeatureMatch(
        feature_id=fid, past_feature="x", status=status, evidence=evidence, reason=""
    )


# ---- comparison checks ----


def test_evidence_ignores_case_spaces_and_punctuation():
    assert evidence_in_abstract("Quick  diagnosis of common DENTAL diseases.", ABSTRACT)
    assert not evidence_in_abstract("detects tooth decay", ABSTRACT)
    assert not evidence_in_abstract("", ABSTRACT)


def test_verified_evidence_keeps_the_label():
    result = check_comparison(
        answer(match("F1", "matched", "diagnosis of common dental diseases")),
        FEATURES,
        ABSTRACT,
        "P1",
    )
    assert result.matches[0].status == "matched"
    assert result.matches[0].evidence_verified


def test_invented_evidence_lowers_the_label_one_step():
    result = check_comparison(
        answer(match("F1", "matched", "detects tooth decay"), match("F2", "partial", "booking")),
        FEATURES,
        ABSTRACT,
        "P1",
    )
    assert [m.status for m in result.matches] == ["partial", "not_mentioned"]
    assert [m.llm_status for m in result.matches] == ["matched", "partial"]
    assert all(m.evidence == "" for m in result.matches)


def test_missing_unknown_and_repeated_labels():
    result = check_comparison(
        answer(
            match("F1", "matched", "diagnosis of common dental diseases"),
            match("F1", "not_mentioned"),  # repeat: the first one wins
            match("F9", "matched", "send periapical X-ray images"),  # unknown id: dropped
        ),
        FEATURES,
        ABSTRACT,
        "P1",
    )
    assert [m.feature_id for m in result.matches] == ["F1", "F2"]
    assert [m.status for m in result.matches] == ["matched", "not_mentioned"]


def test_generic_features_are_never_compared():
    profile = IdeaProfile.example()
    profile.features.append(
        IdeaFeature(name="Login", description="Sign in.", source="idea", is_generic=True)
    )
    assert [name for _, name, _ in core_features(profile)] == ["X-ray dental disease detection"]


def test_mock_comparison_runs_end_to_end():
    comparison, usage = compare_with_project(
        IdeaProfile.example(), "P1", "ToothScan", ABSTRACT, provider=MockProvider()
    )
    assert usage.model == "mock"
    assert comparison.matches[0].status == "matched"


# ---- score ----


def test_cosine_rescaling_and_bands():
    assert rescale_cosine(0.30) == 0.0
    assert rescale_cosine(0.95) == 1.0
    assert rescale_cosine(0.65) == pytest.approx(0.5)
    assert rescale_cosine(None) is None
    assert [band_for(s) for s in (0, 39.9, 40, 69.9, 70, 100)] == [
        "safe", "safe", "warning", "warning", "high_risk", "high_risk"
    ]  # fmt: skip


def test_same_project_scores_high_risk():
    comparison = check_comparison(
        answer(
            match("F1", "matched", "diagnosis of common dental diseases"),
            match("F2", "matched", "send periapical X-ray images"),
        ),
        FEATURES,
        ABSTRACT,
        "P1",
    )
    result = score_project(comparison, problem_cosine=0.9, method_cosine=0.9)
    assert result.score == 100.0
    assert result.band == "high_risk"


def test_only_generic_overlap_scores_safe():
    """Unrelated idea: no core feature matches; only login/payment would be shared."""
    comparison = check_comparison(
        answer(match("F1", "not_mentioned"), match("F2", "not_mentioned"),
               users="different", data="different"),
        FEATURES,
        ABSTRACT,
        "P1",
    )  # fmt: skip
    result = score_project(comparison, problem_cosine=0.40, method_cosine=0.42)
    assert result.score == 0.0
    assert result.band == "safe"


def test_missing_dimensions_share_their_weight():
    comparison = check_comparison(
        answer(
            match("F1", "matched", "diagnosis of common dental diseases"),
            match("F2", "not_mentioned"),
            users="unknown",
            data="not_mentioned",
        ),
        FEATURES,
        ABSTRACT,
        "P1",
    )
    result = score_project(comparison, problem_cosine=0.85, method_cosine=None)
    # only problem (1.0, weight .30) and features (0.5, weight .35) are measured
    assert set(result.weights_used) == {"problem", "features"}
    assert sum(result.weights_used.values()) == pytest.approx(1.0)
    assert result.score == pytest.approx(100 * (0.30 * 1.0 + 0.35 * 0.5) / 0.65, abs=0.1)


def test_idea_score_is_the_closest_project():
    low = score_project(
        check_comparison(answer(match("F1", "not_mentioned"), users="different",
                                data="different"), FEATURES[:1], ABSTRACT, "LOW"),
        0.5, None,
    )  # fmt: skip
    high = score_project(
        check_comparison(
            answer(match("F1", "matched", "diagnosis of common dental diseases")),
            FEATURES[:1], ABSTRACT, "HIGH",
        ),
        0.8, 0.8,
    )  # fmt: skip
    idea = score_idea([low, high])
    assert idea.closest_project_id == "HIGH"
    assert idea.score == high.score
    assert score_idea([]).band == "safe"


# ---- reverse coverage ----


def _checked(statuses_and_past: list[tuple[str, str]]):
    from app.ai.comparison import CheckedMatch, ProjectComparison

    matches = [
        CheckedMatch(f"F{i}", f"feature {i}", status, past, "", "", True, status)
        for i, (status, past) in enumerate(statuses_and_past, start=1)
    ]
    return ProjectComparison("P1", matches, "same", "", "same", "")


def test_idea_containing_the_whole_past_project_counts_as_full_overlap():
    from app.ai.scoring import feature_overlap

    # 8 student features; the 3 the abstract names are all matched, 5 extras not mentioned
    comparison = _checked(
        [
            ("matched", "Ride matching"),
            ("matched", "Live tracking"),
            ("matched", "Verified profiles"),
        ]
        + [("not_mentioned", "")] * 5
    )
    past = ["Ride matching", "Live tracking", "Verified profiles"]
    assert feature_overlap(comparison) == pytest.approx(3 / 8)  # forward only
    assert feature_overlap(comparison, past) == 1.0  # the idea contains the whole past project


def test_reverse_coverage_needs_enough_past_features_and_real_names():
    from app.ai.scoring import feature_overlap

    comparison = _checked([("matched", "Reminders"), ("not_mentioned", "")] * 2)
    assert feature_overlap(comparison, ["Reminders", "Chat"]) == 0.5  # < 3 past features
    # a past feature name the LLM invented does not count
    invented = _checked([("matched", "Something else"), ("not_mentioned", "")])
    assert feature_overlap(invented, ["A", "B", "C"]) == 0.5
    # partial counts half, and each past feature only once
    partial = _checked(
        [("partial", "A"), ("partial", "a"), ("not_mentioned", "")] + [("not_mentioned", "")] * 5
    )
    assert feature_overlap(partial, ["A", "B", "C"]) == pytest.approx(max(1 / 8, 0.5 / 3))
