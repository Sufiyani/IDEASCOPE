"""Similarity score (F3): pure code, no LLM, so the same inputs always give the same score.

Dimensions and weights (PHASE1.md section 8, provisional):

    problem and objectives  30%  embedding cosine, rescaled
    core features           35%  the larger of two coverages (matched = 1, partial = 0.5):
                                 forward: share of the student's core features the past
                                 project has; reverse: share of the past project's core
                                 features the student's idea has (only when the abstract
                                 names at least MIN_PAST_FEATURES core features)
    methodology             15%  embedding cosine, rescaled
    data                    10%  LLM label: same / related / different
    users and domain        10%  LLM label: same / related / different

A dimension that cannot be measured (an empty field, "unknown", "not_mentioned")
is left out and its weight is shared among the others. Generic features never
reach this module, so overlap in login, payment, etc. cannot raise the score.

Why reverse coverage: abstracts are short and name only a few features, while a
student idea often lists many. An idea that contains the whole past project plus a
few additions is a near copy, but its forward coverage stays near 0.5 because the
abstract cannot mention the additions. On the 35 test ideas (cached answers) this
raised correct bands from 32/35 to 34/35 without changing any "different" idea.

The idea's overall score is the highest score over the compared past projects.
Bands: below 40 safe, 40 to below 70 warning, 70 and above high risk.

Raw BGE-M3 cosines of unrelated texts are not near 0 (about 0.3 to 0.5), so they
are rescaled: COSINE_FLOOR and below -> 0, COSINE_CEILING and above -> 1. The
weights, cosine limits and bands are provisional and are calibrated later on
reviewed pairs; they are module constants so the admin settings can replace them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ai.comparison import ProjectComparison

WEIGHTS = {
    "problem": 0.30,
    "features": 0.35,
    "method": 0.15,
    "data": 0.10,
    "users_domain": 0.10,
}
COSINE_FLOOR = 0.45
COSINE_CEILING = 0.85
LABEL_VALUE = {"same": 1.0, "related": 0.5, "different": 0.0}
PARTIAL_VALUE = 0.5
MIN_PAST_FEATURES = 3  # fewer past core features: reverse coverage is too coarse to use
BANDS = [(70.0, "high_risk"), (40.0, "warning"), (0.0, "safe")]


@dataclass
class ProjectScore:
    project_id: str
    score: float  # 0-100
    band: str
    dimensions: dict[str, float | None]  # each 0-1, None = could not be measured
    weights_used: dict[str, float] = field(default_factory=dict)


@dataclass
class IdeaScore:
    score: float
    band: str
    closest_project_id: str | None
    projects: list[ProjectScore]


def rescale_cosine(cosine: float | None) -> float | None:
    if cosine is None:
        return None
    value = (cosine - COSINE_FLOOR) / (COSINE_CEILING - COSINE_FLOOR)
    return min(1.0, max(0.0, value))


def band_for(score: float) -> str:
    return next(name for limit, name in BANDS if score >= limit)


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def feature_overlap(
    comparison: ProjectComparison, past_features: list[str] | None = None
) -> float | None:
    total = len(comparison.matches)
    if total == 0:
        return None
    matched = comparison.count("matched")
    partial = comparison.count("partial")
    forward = (matched + PARTIAL_VALUE * partial) / total

    past = {_norm(name) for name in past_features or [] if name.strip()}
    if len(past) < MIN_PAST_FEATURES:
        return forward
    best: dict[str, float] = {}
    for m in comparison.matches:
        name = _norm(m.past_feature)
        if m.status in ("matched", "partial") and name in past:
            value = 1.0 if m.status == "matched" else PARTIAL_VALUE
            best[name] = max(best.get(name, 0.0), value)
    reverse = sum(best.values()) / len(past)
    return max(forward, reverse)


def score_project(
    comparison: ProjectComparison,
    problem_cosine: float | None,
    method_cosine: float | None,
    past_features: list[str] | None = None,
) -> ProjectScore:
    """Score one past project. Pass None for a cosine whose text is empty on either side.

    past_features: the past project's core (non-generic) feature names, for reverse coverage.
    """
    dimensions: dict[str, float | None] = {
        "problem": rescale_cosine(problem_cosine),
        "features": feature_overlap(comparison, past_features),
        "method": rescale_cosine(method_cosine),
        "data": LABEL_VALUE.get(comparison.data),
        "users_domain": LABEL_VALUE.get(comparison.users_domain),
    }
    present = {name: WEIGHTS[name] for name, value in dimensions.items() if value is not None}
    total_weight = sum(present.values())
    if total_weight == 0:
        return ProjectScore(comparison.project_id, 0.0, "safe", dimensions, {})

    weights_used = {name: weight / total_weight for name, weight in present.items()}
    score = 100 * sum(dimensions[name] * weight for name, weight in weights_used.items())
    score = round(score, 1)
    return ProjectScore(comparison.project_id, score, band_for(score), dimensions, weights_used)


def score_idea(project_scores: list[ProjectScore]) -> IdeaScore:
    """The idea's score is its closest past project's score."""
    if not project_scores:
        return IdeaScore(0.0, "safe", None, [])
    ranked = sorted(project_scores, key=lambda p: p.score, reverse=True)
    top = ranked[0]
    return IdeaScore(top.score, top.band, top.project_id, ranked)
