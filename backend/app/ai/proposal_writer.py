"""Proposal writer (Feature 4): the text of the SSUET proposal and the project plan.

Two Claude calls, each checked by code afterwards:

1. proposal_sections (effort high): background, literature review, problem
   statement, one description per Final Scope feature, tools and methodology.
   The text may cite only the numbered references that code built: the compared
   past projects, then (upload mode) the entries of the student's own reference
   list, copied from the report by code. Any other [n] is removed.
2. project_plan (effort medium): tasks with weeks and owners for the Gantt
   chart. Code clamps weeks to the FYP period and keeps only real member names.

Feature titles, the reference list, ticks and the member table never come from
the LLM: code takes them from the Final Scope, the analysis, the report and the
group. Team size and project length are not passed on from the Idea Profile
(see project_constraints): the group and the SSUET calendar decide them.
Diagrams are made separately (app.ai.diagrams).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.ai.extraction import IdeaProfile
from app.ai.providers.base import LLMProvider, LLMUsage
from app.docgen.gantt import DEFAULT_MILESTONES, Milestone, Task
from app.docgen.proposal_doc import SDG_NAMES, Feature, Tool

PROMPTS = Path(__file__).parent / "prompts"
ALL_MEMBERS = "All members"
PROJECT_TYPE_TEXT = {
    "research": "Research based project",
    "product_service": "Product based / service based project",
    "both": "Research based and product / service based project",
}


# ── input ────────────────────────────────────────────────────────────────────


@dataclass
class ScopeFeature:
    title: str
    description: str = ""
    distinctive: bool = False  # no compared past project offers it (or an accepted suggestion)


@dataclass
class SimilarProjectRef:
    """A compared past project; becomes reference [n] in the order given."""

    title: str
    batch: str
    summary: str  # problem and method, or the start of the abstract
    matched: list[str] = field(default_factory=list)  # student features it already has
    partial: list[str] = field(default_factory=list)

    @property
    def reference(self) -> str:
        return (
            f'"{self.title}," Final Year Project, Department of Software Engineering, '
            f"Sir Syed University of Engineering & Technology, Karachi, Batch {self.batch}."
        )


@dataclass
class ProposalInput:
    title: str
    project_type: str
    profile: IdeaProfile
    features: list[ScopeFeature]
    objectives: list[str]
    members: list[str]
    primary_category: str
    sdgs: list[int]
    form: dict[str, str] = field(default_factory=dict)
    similar: list[SimilarProjectRef] = field(default_factory=list)
    milestones: list[Milestone] = field(default_factory=lambda: list(DEFAULT_MILESTONES))
    student_references: list[str] = field(default_factory=list)  # from an uploaded report

    @property
    def references(self) -> list[str]:
        """The numbered reference list: compared past projects first, then the student's own."""
        return [s.reference for s in self.similar] + list(self.student_references)

    @property
    def constraints(self) -> list[str]:
        return project_constraints(self.profile.constraints)


# A report can say "team of three members" or "30-week timeline" (sometimes from
# placeholders). The member table comes from the group and the schedule from the
# SSUET milestones, so these constraints would only contradict them.
TEAM_SIZE = re.compile(
    r"\b(?:team|group)\b.*\b(?:members?|students?|people|persons?)\b"
    r"|\b(?:\d+|one|two|three|four|five|six)[- ](?:members?|students?|persons?)\b",
    re.IGNORECASE,
)
DURATION = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|eight|ten|twelve)\s*[- ]?\s*"
    r"(?:weeks?|months?|semesters?|years?)\b|\btimeline\b",
    re.IGNORECASE,
)


def project_constraints(constraints: list[str]) -> list[str]:
    """The profile's constraints without team size and project length."""
    return [c for c in constraints if not TEAM_SIZE.search(c) and not DURATION.search(c)]


# ── LLM output models ────────────────────────────────────────────────────────


class FeatureText(BaseModel):
    title: str
    description: str


class ToolItem(BaseModel):
    kind: Literal["Software", "Hardware"]
    name: str
    purpose: str
    how_to_get: str


class ProposalSections(BaseModel):
    background: list[str]
    literature: list[str]
    problem: list[str]
    feature_descriptions: list[FeatureText]
    tools: list[ToolItem]
    methodology: list[str]

    @classmethod
    def example(cls) -> ProposalSections:
        """A realistic answer, returned by the mock provider."""
        return cls(
            background=[
                (
                    "Dental diseases such as caries are often found late because many patients "
                    "cannot visit a specialist quickly. A first opinion on a dental X-ray could help "
                    "them decide when to seek treatment."
                ),
                (
                    "This project will build a mobile application that analyses periapical X-ray "
                    "images with a deep learning model and explains the result in simple language. "
                    "Treatment itself is out of scope."
                ),
            ],
            literature=[
                (
                    "A past SSUET project detected dental diseases from X-ray images with a "
                    "convolutional neural network [1]."
                ),
                (
                    "The proposed project differs because it explains each result in Urdu by voice, "
                    "which none of the compared projects offers."
                ),
            ],
            problem=[
                (
                    "Patients cannot get a quick and understandable first opinion on their dental "
                    "X-rays. The project will deliver a mobile application that gives this opinion."
                )
            ],
            feature_descriptions=[
                FeatureText(
                    title="X-ray dental disease detection",
                    description="The app analyses an uploaded periapical X-ray with a trained "
                    "model and marks the likely disease. This gives patients a first opinion "
                    "within seconds.",
                )
            ],
            tools=[
                ToolItem(kind="Software", name="Python", purpose="model training", how_to_get=""),
                ToolItem(kind="Software", name="Flutter", purpose="mobile app", how_to_get=""),
                ToolItem(
                    kind="Hardware",
                    name="GPU for model training",
                    purpose="training the deep learning model",
                    how_to_get="The group will use free Google Colab GPU time if the lab GPU "
                    "is not available.",
                ),
            ],
            methodology=[
                (
                    "The project will follow an iterative model with two-week sprints so that each "
                    "feature can be tested early."
                ),
                (
                    "The system has three components: a mobile application, a backend API and the "
                    "detection model."
                ),
            ],
        )


class PlanTask(BaseModel):
    name: str
    phase: Literal["Planning", "Documents", "Data", "Development", "Testing", "Closing"]
    start_week: int
    weeks: int
    owners: list[str]


class ProjectPlan(BaseModel):
    planning_intro: str
    tasks: list[PlanTask]

    @classmethod
    def example(cls) -> ProjectPlan:
        """A realistic answer, returned by the mock provider."""
        return cls(
            planning_intro="The project runs over two semesters in six phases. The Gantt chart "
            "and the table below show the tasks, the SSUET milestones and who is responsible "
            "for each task.",
            tasks=[
                PlanTask(
                    name="Requirements and literature study",
                    phase="Planning",
                    start_week=1,
                    weeks=3,
                    owners=[ALL_MEMBERS],
                ),
                PlanTask(
                    name="SRS and SDD documents",
                    phase="Documents",
                    start_week=4,
                    weeks=5,
                    owners=[ALL_MEMBERS],
                ),
                PlanTask(
                    name="Dataset collection and preparation",
                    phase="Data",
                    start_week=5,
                    weeks=4,
                    owners=["Member One"],
                ),
                PlanTask(
                    name="Detection model training",
                    phase="Development",
                    start_week=9,
                    weeks=6,
                    owners=["Member One"],
                ),
                PlanTask(
                    name="Mobile app and backend API",
                    phase="Development",
                    start_week=9,
                    weeks=7,
                    owners=["Member Two"],
                ),
                PlanTask(
                    name="Integration and testing",
                    phase="Testing",
                    start_week=16,
                    weeks=6,
                    owners=[ALL_MEMBERS],
                ),
                PlanTask(
                    name="Final report and defense preparation",
                    phase="Closing",
                    start_week=29,
                    weeks=4,
                    owners=[ALL_MEMBERS],
                ),
            ],
        )


# ── messages ─────────────────────────────────────────────────────────────────


def _lines(items: list[str]) -> str:
    return "\n".join(f"- {x}" for x in items if x) or "- (none)"


def build_sections_message(data: ProposalInput) -> str:
    p = data.profile
    parts = [
        f"Title: {data.title}",
        f"Project type: {PROJECT_TYPE_TEXT.get(data.project_type, data.project_type)}",
        f"Category: {data.primary_category}",
        "SDGs: " + ", ".join(f"{n} {SDG_NAMES.get(n, '')}" for n in data.sdgs),
        "",
        "Objectives (Final Scope):",
        _lines(data.objectives or p.objectives),
        "",
        "Final Scope features (keep these titles exactly, in this order):",
    ]
    for i, f in enumerate(data.features, start=1):
        mark = " [distinctive]" if f.distinctive else ""
        parts.append(f"{i}. {f.title}{mark}: {f.description}".rstrip(": "))
    parts += [
        "",
        "Idea Profile:",
        f"- Summary: {p.summary}",
        f"- Problem: {p.problem}",
        f"- Target users: {', '.join(p.target_users) or '(not given)'}",
        f"- Method: {p.method or '(not given)'}",
        f"- Data: {p.data or '(not given)'}",
        f"- Technologies mentioned: {', '.join(p.technologies) or '(none)'}",
        f"- Constraints: {'; '.join(data.constraints) or '(none)'}",
        "",
        "Form answers:",
        _lines([f"{k}: {v}" for k, v in data.form.items()]),
        "",
        "Compared past SSUET projects (cite as [n]):",
    ]
    if not data.similar:
        parts.append("- (no closely related past project was found)")
    for i, s in enumerate(data.similar, start=1):
        parts.append(f"[{i}] {s.title} (Batch {s.batch}): {s.summary}")
        if s.matched:
            parts.append(f"    already has: {'; '.join(s.matched)}")
        if s.partial:
            parts.append(f"    partly has: {'; '.join(s.partial)}")
    if data.student_references:
        parts += ["", "The student's own references, from their report (cite as [n]):"]
        first = len(data.similar) + 1
        for i, ref in enumerate(data.student_references, start=first):
            parts.append(f"[{i}] {ref}")
    return "\n".join(parts)


def build_plan_message(data: ProposalInput, sections: ProposalSections) -> str:
    milestones = "\n".join(f"- week {m.week}: {m.name}" for m in data.milestones)
    return "\n".join(
        [
            f"Title: {data.title}",
            "Group members (use these names exactly):",
            _lines(data.members),
            "",
            "Features:",
            _lines([f.title for f in data.features]),
            "",
            "Methodology summary:",
            " ".join(sections.methodology)[:2500],
            "",
            f"Constraints: {'; '.join(data.constraints) or '(none)'}",
            f"Uses data or AI models: {data.profile.data or 'not stated'}",
            "",
            "SSUET milestones (weeks from the FYP start):",
            milestones,
        ]
    )


# ── code checks ──────────────────────────────────────────────────────────────

CITATION = re.compile(r"\s?\[(\d+)\]")


def clean_citations(paragraphs: list[str], reference_count: int) -> tuple[list[str], list[int]]:
    """Remove [n] markers that point to no reference; return the text and the removed numbers."""
    removed: list[int] = []

    def keep(match: re.Match) -> str:
        n = int(match.group(1))
        if 1 <= n <= reference_count:
            return match.group(0)
        removed.append(n)
        return ""

    return [CITATION.sub(keep, p) for p in paragraphs], removed


def merge_features(scope: list[ScopeFeature], written: list[FeatureText]) -> list[Feature]:
    """Final Scope titles in their order, with the LLM's description when it wrote one."""
    by_title = {" ".join(w.title.lower().split()): w.description for w in written}
    out = []
    for i, f in enumerate(scope):
        text = by_title.get(" ".join(f.title.lower().split()))
        if text is None and i < len(written) and len(written) == len(scope):
            text = written[i].description  # same order, title slightly reworded
        out.append(Feature(f.title, (text or f.description).strip(), f.distinctive))
    return out


def clean_plan(plan: ProjectPlan, members: list[str], milestones: list[Milestone]) -> list[Task]:
    """Clamp weeks to the FYP period and keep only real member names as owners."""
    last = max((m.week for m in milestones), default=34) - 1
    names = {m.lower(): m for m in members}
    tasks = []
    for t in plan.tasks:
        start = min(max(t.start_week, 1), last)
        weeks = max(1, min(t.weeks, last - start + 1))
        owners = [names[o.lower()] for o in t.owners if o.lower() in names]
        tasks.append(Task(t.name.strip(), start, weeks, owners or [ALL_MEMBERS], t.phase))
    return sorted(tasks, key=lambda t: (t.start_week, t.end_week))


@dataclass
class WrittenProposal:
    background: list[str]
    literature: list[str]
    problem: list[str]
    features: list[Feature]
    tools: list[Tool]
    methodology: list[str]
    planning_intro: str
    schedule: list[Task]
    references: list[str]
    notes: list[str] = field(default_factory=list)  # what code corrected, for the logs


def write_sections(data: ProposalInput, provider: LLMProvider) -> tuple[ProposalSections, LLMUsage]:
    """Step 1: every text section of the proposal (the long call)."""
    if not data.features:
        raise ValueError("the Final Scope has no features")
    return provider.complete_json(
        task="proposal_sections",
        system=(PROMPTS / "proposal_sections.md").read_text(encoding="utf-8"),
        user=build_sections_message(data),
        output_model=ProposalSections,
        effort="high",
    )


def write_plan(
    data: ProposalInput, sections: ProposalSections, provider: LLMProvider
) -> tuple[ProjectPlan, LLMUsage]:
    """Step 2: tasks, owners and weeks (needs the sections)."""
    return provider.complete_json(
        task="project_plan",
        system=(PROMPTS / "project_plan.md").read_text(encoding="utf-8"),
        user=build_plan_message(data, sections),
        output_model=ProjectPlan,
        effort="medium",
    )


@dataclass
class SectionParts:
    """What the diagrams, the defense questions and the final document all take from
    the written sections (computed once, so every user sees exactly the same text)."""

    texts: dict[str, list[str]]
    features: list[Feature]
    tools: list[Tool]
    notes: list[str]


def section_parts(data: ProposalInput, sections: ProposalSections) -> SectionParts:
    notes = []
    references = data.references
    texts = {}
    for name in ("background", "literature", "problem", "methodology"):
        cleaned, removed = clean_citations(getattr(sections, name), len(references))
        texts[name] = [p.strip() for p in cleaned if p.strip()]
        if removed:
            notes.append(f"{name}: removed citation(s) {removed} with no reference")
    features = merge_features(data.features, sections.feature_descriptions)
    notes += [f"feature '{f.title}' has no description" for f in features if not f.description]
    tools = [Tool(t.kind, t.name, t.purpose, t.how_to_get) for t in sections.tools]
    return SectionParts(texts, features, tools, notes)


def build_written(data: ProposalInput, parts: SectionParts, plan: ProjectPlan) -> WrittenProposal:
    return WrittenProposal(
        background=parts.texts["background"],
        literature=parts.texts["literature"],
        problem=parts.texts["problem"],
        features=parts.features,
        tools=parts.tools,
        methodology=parts.texts["methodology"],
        planning_intro=plan.planning_intro.strip(),
        schedule=clean_plan(plan, data.members, data.milestones),
        references=data.references,
        notes=parts.notes,
    )


def write_proposal(
    data: ProposalInput, provider: LLMProvider
) -> tuple[WrittenProposal, list[LLMUsage]]:
    """Sections, then the plan, one after the other (kept for the evaluation scripts)."""
    sections, u1 = write_sections(data, provider)
    plan, u2 = write_plan(data, sections, provider)
    return build_written(data, section_parts(data, sections), plan), [u1, u2]


def check_written(w: WrittenProposal) -> list[str]:
    """Consistency check before the document is made; an empty list means it is complete.

    A missing feature description is only a note (the feature title is still listed);
    an empty main section stops the job, because the proposal would be unusable.
    """
    problems = [
        f"section '{name}' is empty"
        for name in ("background", "literature", "problem", "methodology")
        if not getattr(w, name)
    ]
    if not w.tools:
        problems.append("no tools listed")
    if not w.schedule:
        problems.append("the plan has no tasks")
    return problems
