"""Category and SDG suggestion (F4, F5) and the quota warning.

- suggest_category_sdgs: the LLM picks the primary (and optional secondary)
  SSUET category and one to three SDGs for a new idea, each with a reason, and
  says when it disagrees with the students' own choice.
- quota_warnings: pure code. Given this year's accepted counts and the limits set
  by the admin, it warns (never blocks) when a category or SDG is full or nearly
  full. Only the primary category counts; every SDG counts (PHASE1.md section 9).
  The counts come from SQL on accepted proposals once the database exists.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, field_validator

from app.ai.extraction import SDG, Category, IdeaProfile, SecondaryCategory, official_category
from app.ai.providers.base import LLMProvider, LLMUsage
from app.ai.providers.factory import get_provider

PROMPT_FILE = Path(__file__).parent / "prompts" / "category_sdg_suggestion.md"
NEAR_FULL_SHARE = 0.8  # warn when this share of the limit is used


class SdgChoice(BaseModel):
    number: SDG
    reason: str


class CategorySdgSuggestion(BaseModel):
    primary_category: Category
    secondary_category: SecondaryCategory
    category_reason: str
    sdgs: list[SdgChoice]
    student_choice_note: str

    _official_category = field_validator("primary_category", "secondary_category", mode="before")(
        official_category
    )

    @classmethod
    def example(cls) -> CategorySdgSuggestion:
        """A realistic answer, returned by the mock provider."""
        return cls(
            primary_category="E-Health",
            secondary_category="Artificial Intelligence and Big Data",
            category_reason="An AI tool whose main purpose is diagnosing dental disease.",
            sdgs=[
                SdgChoice(number=3, reason="Gives earlier and cheaper dental diagnosis."),
                SdgChoice(number=9, reason="Brings AI image analysis into dental care."),
            ],
            student_choice_note="",
        )

    @property
    def sdg_numbers(self) -> list[int]:
        return list(dict.fromkeys(choice.number for choice in self.sdgs))


def build_classification_message(
    profile: IdeaProfile, student_category: str = "", student_sdgs: list[int] | None = None
) -> str:
    profile_fields = profile.model_dump(exclude={"keywords"})
    profile_fields["features"] = [
        f"{f['name']}: {f['description']}" for f in profile_fields["features"]
    ]
    chosen_sdgs = ", ".join(str(n) for n in student_sdgs or []) or "(not given)"
    return (
        "IDEA PROFILE\n"
        f"{json.dumps(profile_fields, indent=1, ensure_ascii=False)}\n\n"
        "STUDENTS' OWN CHOICE\n"
        f"Category: {student_category or '(not given)'}\n"
        f"SDGs: {chosen_sdgs}"
    )


def suggest_category_sdgs(
    profile: IdeaProfile,
    student_category: str = "",
    student_sdgs: list[int] | None = None,
    provider: LLMProvider | None = None,
) -> tuple[CategorySdgSuggestion, LLMUsage]:
    provider = provider or get_provider()
    return provider.complete_json(
        task="category_sdg",
        system=PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_classification_message(profile, student_category, student_sdgs),
        output_model=CategorySdgSuggestion,
        effort="medium",
    )


@dataclass
class QuotaWarning:
    kind: str  # "category" or "sdg"
    name: str  # category name, or "SDG 3"
    accepted: int
    limit: int
    level: str  # "full" or "nearly_full"

    @property
    def message(self) -> str:
        left = max(self.limit - self.accepted, 0)
        if self.level == "full" and self.limit == 0:
            return f"{self.name}: closed this year (limit 0). Consider a backup idea."
        if self.level == "full":
            return (
                f"{self.name}: {self.accepted} of {self.limit} accepted, no places left. "
                "Consider a backup idea."
            )
        places = "place" if left == 1 else "places"
        return f"{self.name}: {self.accepted} of {self.limit} accepted, {left} {places} left."


def _check(kind: str, name: str, accepted: int, limit: int | None) -> QuotaWarning | None:
    # No limit set: nothing to warn about. A limit of 0 means the admin closed it for the
    # year, so it is full (the same rule as the quota status page).
    if limit is None or limit < 0:
        return None
    if accepted >= limit:
        return QuotaWarning(kind, name, accepted, limit, "full")
    if accepted >= NEAR_FULL_SHARE * limit:
        return QuotaWarning(kind, name, accepted, limit, "nearly_full")
    return None


def quota_warnings(
    primary_category: str,
    sdgs: list[int],
    accepted_categories: dict[str, int],
    accepted_sdgs: dict[int, int],
    category_limits: dict[str, int],
    sdg_limits: dict[int, int],
) -> list[QuotaWarning]:
    """Warnings for the suggested primary category and every suggested SDG."""
    warnings = [
        _check(
            "category",
            primary_category,
            accepted_categories.get(primary_category, 0),
            category_limits.get(primary_category),
        )
    ]
    for number in dict.fromkeys(sdgs):
        warnings.append(
            _check("sdg", f"SDG {number}", accepted_sdgs.get(number, 0), sdg_limits.get(number))
        )
    return [w for w in warnings if w is not None]
