"""Turn free text into structured profiles with the LLM.

- extract_abstract: one past project abstract -> problem, objectives, users,
  method, data, technologies, results, features (core or generic, each with a
  quote from the abstract as evidence), category and SDGs.
- extract_idea_profile: a student's new idea (any language) plus the form ->
  the same fields in English, so it can be compared with past projects.

Anything the text does not mention stays empty.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.ai.providers.base import LLMProvider, LLMUsage
from app.ai.providers.factory import get_provider

PROMPTS = Path(__file__).parent / "prompts"
PROMPT_FILE = PROMPTS / "extract_abstract.md"
IDEA_PROMPT_FILE = PROMPTS / "idea_profile.md"

# The 12 categories exactly as named on the SSUET proposal form (same as
# app.core.seed_data.CATEGORY_NAMES, which fills the categories table; a test checks both).
Category = Literal[
    "Artificial Intelligence and Big Data",
    "Augmented and Virtual Reality",
    "E-Health",
    "E-Commerce",
    "Internet of Things (IoT)",
    "Block Chain",
    "Cloud Computing and Cyber Security",
    "Game Development",
    "Graphics Animation",
    "Nano Technology",
    "Shared Economy",
    "Other",
]
SecondaryCategory = Literal[
    "None",
    "Artificial Intelligence and Big Data",
    "Augmented and Virtual Reality",
    "E-Health",
    "E-Commerce",
    "Internet of Things (IoT)",
    "Block Chain",
    "Cloud Computing and Cyber Security",
    "Game Development",
    "Graphics Animation",
    "Nano Technology",
    "Shared Economy",
    "Other",
]
SDG = Literal[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]

# Short names used before 2026-11-29; answers saved with them are still read correctly.
LEGACY_CATEGORY_NAMES = {
    "AI and Big Data": "Artificial Intelligence and Big Data",
    "AR and VR": "Augmented and Virtual Reality",
    "IoT": "Internet of Things (IoT)",
}


def official_category(value: object) -> object:
    """Map an old short category name to its official name; leave anything else unchanged."""
    return LEGACY_CATEGORY_NAMES.get(value, value) if isinstance(value, str) else value


class ExtractedFeature(BaseModel):
    name: str
    description: str
    evidence: str = Field(description="Phrase copied word for word from the abstract")
    is_generic: bool


class AbstractExtraction(BaseModel):
    problem: str
    objectives: list[str]
    target_users: list[str]
    method: str
    data: str
    technologies: list[str]
    results: str
    features: list[ExtractedFeature]
    primary_category: Category
    secondary_category: SecondaryCategory
    category_reason: str
    sdgs: list[SDG]
    sdg_reason: str

    _official_category = field_validator("primary_category", "secondary_category", mode="before")(
        official_category
    )

    @classmethod
    def example(cls) -> AbstractExtraction:
        """A realistic answer, returned by the mock provider."""
        return cls(
            problem="Dental care is costly and trained dentists are not available everywhere.",
            objectives=["Detect dental diseases from periapical X-rays"],
            target_users=["patients", "dentists"],
            method="A YOLO-based deep learning model analyses periapical X-ray images.",
            data="Periapical X-ray images",
            technologies=["YOLO"],
            results="",
            features=[
                ExtractedFeature(
                    name="X-ray dental disease detection",
                    description="Finds dental diseases in uploaded periapical X-rays.",
                    evidence="diagnosing dental diseases through AI powered analysis",
                    is_generic=False,
                ),
                ExtractedFeature(
                    name="User login",
                    description="Users sign in to the application.",
                    evidence="login",
                    is_generic=True,
                ),
            ],
            primary_category="E-Health",
            secondary_category="Artificial Intelligence and Big Data",
            category_reason="An AI diagnostic tool for dental health.",
            sdgs=[3, 9],
            sdg_reason="Improves access to health care with an innovative AI tool.",
        )


def build_user_message(title: str, abstract: str, sdg_text: str) -> str:
    return (
        f"Title: {title}\n\n"
        f"Abstract:\n{abstract}\n\n"
        f"Students' own SDG text: {sdg_text or '(not given)'}"
    )


def extract_abstract(
    title: str,
    abstract: str,
    sdg_text: str = "",
    provider: LLMProvider | None = None,
) -> tuple[AbstractExtraction, LLMUsage]:
    provider = provider or get_provider()
    return provider.complete_json(
        task="extract_abstract",
        system=PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_user_message(title, abstract, sdg_text),
        output_model=AbstractExtraction,
        effort="low",
    )


class IdeaFeature(BaseModel):
    name: str
    description: str
    source: Literal["idea", "form"]
    is_generic: bool


class IdeaProfile(BaseModel):
    summary: str
    problem: str
    objectives: list[str]
    target_users: list[str]
    method: str
    data: str
    technologies: list[str]
    constraints: list[str]
    keywords: list[str]
    features: list[IdeaFeature]

    @classmethod
    def example(cls) -> IdeaProfile:
        """A realistic answer, returned by the mock provider."""
        return cls(
            summary="A mobile app that detects dental diseases from X-ray images.",
            problem="People cannot easily get dental diseases diagnosed early.",
            objectives=["Detect dental diseases from X-ray images"],
            target_users=["patients"],
            method="",
            data="Dental X-ray images",
            technologies=[],
            constraints=[],
            keywords=["dental", "x-ray", "disease detection", "deep learning", "mobile app"],
            features=[
                IdeaFeature(
                    name="X-ray dental disease detection",
                    description="Detects dental diseases in an uploaded X-ray image.",
                    source="idea",
                    is_generic=False,
                )
            ],
        )


def build_idea_message(idea_text: str, form: dict[str, str] | None) -> str:
    form_lines = [f"- {key}: {value}" for key, value in (form or {}).items() if value]
    return f"Idea:\n{idea_text}\n\nForm:\n" + ("\n".join(form_lines) or "(not given)")


def extract_idea_profile(
    idea_text: str,
    form: dict[str, str] | None = None,
    provider: LLMProvider | None = None,
) -> tuple[IdeaProfile, LLMUsage]:
    provider = provider or get_provider()
    return provider.complete_json(
        task="idea_profile",
        system=IDEA_PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_idea_message(idea_text, form),
        output_model=IdeaProfile,
        effort="medium",
    )


def search_text(
    title: str,
    problem: str,
    method: str,
    target_users: list[str],
    core_features: list[tuple[str, str]],
) -> str:
    """The text embedded for search, built the same way for past projects and new ideas."""
    parts = [
        title,
        problem,
        method,
        "Users: " + ", ".join(target_users) if target_users else "",
        "Features: " + "; ".join(f"{name}: {desc}" for name, desc in core_features)
        if core_features
        else "",
    ]
    return ". ".join(part for part in parts if part)


def abstract_search_text(title: str, extraction: AbstractExtraction) -> str:
    core = [(f.name, f.description) for f in extraction.features if not f.is_generic]
    return search_text(title, extraction.problem, extraction.method, extraction.target_users, core)


def idea_search_text(profile: IdeaProfile) -> str:
    core = [(f.name, f.description) for f in profile.features if not f.is_generic]
    return search_text(profile.summary, profile.problem, profile.method, profile.target_users, core)
