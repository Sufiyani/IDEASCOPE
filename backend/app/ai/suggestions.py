"""Feature suggestions (F6): ideas that make the student's project more original.

The LLM sees the Idea Profile (with constraints), the checked comparisons with
the closest past projects and those projects' core features, and writes four to
six suggestions (strengthen / new_feature / differentiate), each with a reason,
difficulty, resources and risk. All of them are labelled as AI suggestions.

Code then checks each suggestion against the past projects' core features with
embeddings: a suggestion whose text is very close to a feature a past project
already has (cosine >= OVERLAP_COSINE) is marked, because suggesting existing
work would make the idea less original. Marked suggestions are not shown to the
student by default. The threshold is provisional.

Research-paper based suggestions (Semantic Scholar) are optional and come later.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel

from app.ai.comparison import ProjectComparison
from app.ai.extraction import AbstractExtraction, IdeaProfile
from app.ai.providers.base import LLMProvider, LLMUsage
from app.ai.providers.factory import get_provider

PROMPT_FILE = Path(__file__).parent / "prompts" / "feature_suggestions.md"
OVERLAP_COSINE = 0.80

SuggestionType = Literal["strengthen", "new_feature", "differentiate"]
Difficulty = Literal["easy", "medium", "hard"]
STATUS_TEXT = {"matched": "matched", "partial": "partial", "not_mentioned": "not mentioned"}


class FeatureSuggestion(BaseModel):
    type: SuggestionType
    title: str
    description: str
    reason: str
    related_feature: str
    difficulty: Difficulty
    resources: list[str]
    risk: str


class SuggestionList(BaseModel):
    suggestions: list[FeatureSuggestion]

    @classmethod
    def example(cls) -> SuggestionList:
        """A realistic answer, returned by the mock provider."""
        return cls(
            suggestions=[
                FeatureSuggestion(
                    type="new_feature",
                    title="Treatment cost estimate for patients",
                    description=(
                        "After a disease is detected, estimate the likely treatment cost in "
                        "Karachi clinics. A small table of local prices feeds a simple model."
                    ),
                    reason="ToothScan AI and SmileCheck AI detect diseases but give no cost guidance.",
                    related_feature="",
                    difficulty="medium",
                    resources=["Survey of local clinic prices"],
                    risk="Prices change often, so the table must be easy to update.",
                )
            ]
        )


@dataclass
class PastProjectContext:
    """What the suggestion step needs to know about one compared past project."""

    project_id: str
    title: str
    extraction: AbstractExtraction
    comparison: ProjectComparison


@dataclass
class CheckedSuggestion:
    suggestion: FeatureSuggestion
    overlaps_with: str  # "Project title: feature name" when too close to existing work
    overlap_cosine: float

    @property
    def shown(self) -> bool:
        return not self.overlaps_with


def build_suggestion_message(profile: IdeaProfile, past: list[PastProjectContext]) -> str:
    own = [f for f in profile.features if not f.is_generic]
    lines = [
        "STUDENT IDEA",
        f"Summary: {profile.summary}",
        f"Problem: {profile.problem or '(not stated)'}",
        f"Users: {', '.join(profile.target_users) or '(not stated)'}",
        f"Technologies: {', '.join(profile.technologies) or '(not stated)'}",
        f"Constraints: {'; '.join(profile.constraints) or '(none stated)'}",
        "Core features (with how they compare to the past projects below):",
    ]
    for feature in own:
        labels = []
        for project in past:
            match = next(
                (m for m in project.comparison.matches if m.feature_name == feature.name), None
            )
            if match:
                labels.append(f"{project.title}: {STATUS_TEXT[match.status]}")
        lines.append(f"- {feature.name}: {feature.description} [{'; '.join(labels) or '-'}]")

    lines.append("\nCLOSEST PAST PROJECTS")
    if not past:
        lines.append("(none: no past project is similar to this idea)")
    for project in past:
        lines.append(f"{project.title}")
        for f in project.extraction.features:
            if not f.is_generic:
                lines.append(f"- {f.name}: {f.description}")
    return "\n".join(lines)


def check_overlaps(
    suggestions: list[FeatureSuggestion], past: list[PastProjectContext], embedder
) -> list[CheckedSuggestion]:
    """Mark suggestions whose text is very close to a past project's core feature."""
    past_features = [
        (project.title, f.name, f"{f.name}: {f.description}")
        for project in past
        for f in project.extraction.features
        if not f.is_generic
    ]
    if not suggestions:
        return []
    if not past_features or embedder is None:
        return [CheckedSuggestion(s, "", 0.0) for s in suggestions]

    suggestion_vectors = embedder.encode([f"{s.title}: {s.description}" for s in suggestions])
    feature_vectors = embedder.encode([text for _, _, text in past_features])
    similarities = np.asarray(suggestion_vectors) @ np.asarray(feature_vectors).T

    checked = []
    for suggestion, row in zip(suggestions, similarities):
        best = int(np.argmax(row))
        cosine = float(row[best])
        title, name, _ = past_features[best]
        overlaps = f"{title}: {name}" if cosine >= OVERLAP_COSINE else ""
        checked.append(CheckedSuggestion(suggestion, overlaps, cosine))
    return checked


def suggest_features(
    profile: IdeaProfile,
    past: list[PastProjectContext],
    embedder=None,
    provider: LLMProvider | None = None,
) -> tuple[list[CheckedSuggestion], LLMUsage]:
    """One LLM call, then the overlap check (skipped when no embedder is given)."""
    provider = provider or get_provider()
    answer, usage = provider.complete_json(
        task="feature_suggestions",
        system=PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_suggestion_message(profile, past),
        output_model=SuggestionList,
        effort="medium",
    )
    return check_overlaps(answer.suggestions, past, embedder), usage
