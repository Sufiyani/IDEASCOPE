"""Feature comparison (F2): the student's core features against one past project.

The LLM labels each core feature of the idea "matched", "partial" or
"not_mentioned", with a phrase from the abstract as evidence, and judges whether
users/domain and data are the same. Code then checks the answer:

- every core feature gets exactly one label (a missing one becomes "not_mentioned",
  unknown ids and repeats are dropped);
- evidence must appear word for word in the abstract. If it does not, the label
  is lowered one step (matched -> partial, partial -> not_mentioned), because a
  claim of overlap without proof must not count fully.

Generic features (login, payment, ...) are never sent, so they cannot add to the
similarity score.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.ai.extraction import AbstractExtraction, IdeaProfile
from app.ai.providers.base import LLMProvider, LLMUsage
from app.ai.providers.factory import get_provider

PROMPT_FILE = Path(__file__).parent / "prompts" / "feature_comparison.md"

MatchStatus = Literal["matched", "partial", "not_mentioned"]
Overlap = Literal["same", "related", "different", "unknown"]
DataOverlap = Literal["same", "related", "different", "not_mentioned"]

LOWER = {"matched": "partial", "partial": "not_mentioned", "not_mentioned": "not_mentioned"}


class FeatureMatch(BaseModel):
    feature_id: str
    past_feature: str
    status: MatchStatus
    evidence: str
    reason: str


class FeatureComparison(BaseModel):
    """What the LLM returns for one idea / past project pair."""

    matches: list[FeatureMatch]
    users_domain: Overlap
    users_domain_reason: str
    data: DataOverlap
    data_reason: str

    @classmethod
    def example(cls) -> FeatureComparison:
        """A realistic answer, returned by the mock provider."""
        return cls(
            matches=[
                FeatureMatch(
                    feature_id="F1",
                    past_feature="AI dental disease detection",
                    status="matched",
                    evidence="diagnosis of common dental diseases",
                    reason="Both detect dental diseases from X-ray images.",
                )
            ],
            users_domain="same",
            users_domain_reason="Both serve people who need a dental diagnosis.",
            data="same",
            data_reason="Both use dental X-ray images.",
        )


@dataclass
class CheckedMatch:
    """One student core feature after the code checks."""

    feature_id: str
    feature_name: str
    status: MatchStatus
    past_feature: str
    evidence: str
    reason: str
    evidence_verified: bool
    llm_status: MatchStatus  # the label before the evidence check


@dataclass
class ProjectComparison:
    """The checked comparison of the idea with one past project."""

    project_id: str
    matches: list[CheckedMatch]
    users_domain: Overlap
    users_domain_reason: str
    data: DataOverlap
    data_reason: str

    def count(self, status: MatchStatus) -> int:
        return sum(m.status == status for m in self.matches)


def core_features(profile: IdeaProfile) -> list[tuple[str, str, str]]:
    """(id, name, description) of the idea's core features, numbered F1, F2, ..."""
    core = [f for f in profile.features if not f.is_generic]
    return [(f"F{i}", f.name, f.description) for i, f in enumerate(core, start=1)]


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text.lower())).strip()


def evidence_in_abstract(evidence: str, abstract: str) -> bool:
    """True when the evidence phrase appears in the abstract (case, spaces, punctuation ignored)."""
    phrase = normalise(evidence)
    return bool(phrase) and phrase in normalise(abstract)


def build_comparison_message(
    profile: IdeaProfile,
    features: list[tuple[str, str, str]],
    title: str,
    abstract: str,
    extraction: AbstractExtraction | None,
) -> str:
    idea_lines = "\n".join(f"- {fid}: {name}: {desc}" for fid, name, desc in features)
    past_features = (
        "\n".join(f"- {f.name}: {f.description}" for f in extraction.features if not f.is_generic)
        if extraction
        else ""
    )
    return (
        "STUDENT IDEA\n"
        f"Summary: {profile.summary}\n"
        f"Problem: {profile.problem or '(not stated)'}\n"
        f"Users: {', '.join(profile.target_users) or '(not stated)'}\n"
        f"Data: {profile.data or '(not stated)'}\n"
        f"Core features:\n{idea_lines}\n\n"
        "PAST PROJECT\n"
        f"Title: {title}\n"
        f"Abstract:\n{abstract}\n\n"
        f"Extracted features:\n{past_features or '(none)'}"
    )


def check_comparison(
    answer: FeatureComparison,
    features: list[tuple[str, str, str]],
    abstract: str,
    project_id: str,
) -> ProjectComparison:
    """Apply the code rules to the LLM answer (see the module docstring)."""
    by_id: dict[str, FeatureMatch] = {}
    for match in answer.matches:
        by_id.setdefault(match.feature_id.strip(), match)

    checked = []
    for fid, name, _ in features:
        match = by_id.get(fid)
        if match is None:
            checked.append(
                CheckedMatch(
                    fid, name, "not_mentioned", "", "", "No label returned.", False, "not_mentioned"
                )
            )
            continue
        status: MatchStatus = match.status
        evidence = match.evidence.strip() if status != "not_mentioned" else ""
        verified = status != "not_mentioned" and evidence_in_abstract(evidence, abstract)
        if status != "not_mentioned" and not verified:
            status = LOWER[status]
        checked.append(
            CheckedMatch(
                feature_id=fid,
                feature_name=name,
                status=status,
                past_feature=match.past_feature if status != "not_mentioned" else "",
                evidence=evidence if verified else "",
                reason=match.reason,
                evidence_verified=verified,
                llm_status=match.status,
            )
        )

    return ProjectComparison(
        project_id=project_id,
        matches=checked,
        users_domain=answer.users_domain,
        users_domain_reason=answer.users_domain_reason,
        data=answer.data,
        data_reason=answer.data_reason,
    )


def compare_with_project(
    profile: IdeaProfile,
    project_id: str,
    title: str,
    abstract: str,
    extraction: AbstractExtraction | None = None,
    provider: LLMProvider | None = None,
) -> tuple[ProjectComparison, LLMUsage | None]:
    """Compare the idea's core features with one past project (one LLM call).

    With no core features there is nothing to compare, so no call is made.
    """
    features = core_features(profile)
    if not features:
        answer = FeatureComparison(
            matches=[],
            users_domain="unknown",
            users_domain_reason="",
            data="not_mentioned",
            data_reason="",
        )
        return check_comparison(answer, features, abstract, project_id), None

    provider = provider or get_provider()
    answer, usage = provider.complete_json(
        task="feature_comparison",
        system=PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_comparison_message(profile, features, title, abstract, extraction),
        output_model=FeatureComparison,
        effort="medium",
    )
    return check_comparison(answer, features, abstract, project_id), usage
