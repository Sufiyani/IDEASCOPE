"""Suggested proposal defense questions for the committee (Agent 2, Feature 5).

One Claude call per generated proposal, made at the end of the generate_proposal
job (a proposal must be generated before it is submitted, so every submitted
proposal has questions). The questions are saved on the latest analysis and are
shown only to admins: students never see them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.ai.providers.base import LLMProvider, LLMUsage

PROMPT_FILE = Path(__file__).parent / "prompts" / "defense_questions.md"

Topic = Literal["originality", "technical", "data", "feasibility", "evaluation", "scope"]


class DefenseQuestion(BaseModel):
    topic: Topic
    question: str
    listen_for: str
    based_on: str


class DefenseQuestionSet(BaseModel):
    questions: list[DefenseQuestion]

    @classmethod
    def example(cls) -> DefenseQuestionSet:
        """A realistic answer, returned by the mock provider."""
        return cls(
            questions=[
                DefenseQuestion(
                    topic="originality",
                    question="ToothScan AI already detects dental diseases from X-rays. What "
                    "will your detection do that it does not?",
                    listen_for="A concrete difference such as other diseases, other image types "
                    "or the Urdu explanation, not only a different interface.",
                    based_on="Matched feature with ToothScan AI: X-ray detection",
                ),
                DefenseQuestion(
                    topic="data",
                    question="Where will you get labelled periapical X-ray images, and how many "
                    "do you need?",
                    listen_for="A named public dataset or a clinic agreement, and a realistic "
                    "number of images per disease.",
                    based_on="Method: deep learning on X-ray images",
                ),
            ]
        )


@dataclass
class DefenseInput:
    title: str
    objectives: list[str]
    features: list[tuple[str, bool]]  # (title, distinctive)
    methodology: list[str]
    tools: list[str]
    constraints: list[str]
    score: float
    band: str
    similar: list[tuple[str, list[str]]] = field(default_factory=list)  # (title, matched features)
    issues: list[str] = field(default_factory=list)  # quota / same-batch reasons


def build_defense_message(d: DefenseInput) -> str:
    lines = [f"Title: {d.title}", "Objectives:", *[f"- {o}" for o in d.objectives], "Features:"]
    lines += [f"- {t}{' [distinctive]' if dist else ''}" for t, dist in d.features]
    lines += ["Methodology:", *d.methodology, "Tools: " + ", ".join(d.tools)]
    lines += ["Constraints: " + ("; ".join(d.constraints) or "(none)")]
    lines += [
        f"Similarity to past projects: {d.score:.0f}/100 ({d.band})",
        "Similar past projects:",
    ]
    if not d.similar:
        lines.append("- (no closely related past project)")
    for title, matched in d.similar:
        lines.append(
            f"- {title}: already has {'; '.join(matched) if matched else 'none of the features'}"
        )
    lines += ["Issues found by the system:", *([f"- {i}" for i in d.issues] or ["- (none)"])]
    return "\n".join(lines)


def suggest_defense_questions(
    data: DefenseInput, provider: LLMProvider
) -> tuple[list[DefenseQuestion], LLMUsage]:
    answer, usage = provider.complete_json(
        task="defense_questions",
        system=PROMPT_FILE.read_text(encoding="utf-8"),
        user=build_defense_message(data),
        output_model=DefenseQuestionSet,
        effort="medium",
    )
    questions = [q for q in answer.questions if q.question.strip()][:10]
    return questions, usage
