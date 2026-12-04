"""The full idea analysis (Agent 1, steps F1-F6): one call turns an idea into a Readiness Report.

    idea text + form
      -> Idea Profile (LLM)
      -> hybrid search over the knowledge base (top 5)
      -> feature comparison with the closest projects (LLM, checked by code)
      -> similarity score and risk band (code)
      -> category and SDGs (LLM) + quota warnings (code)
      -> feature suggestions (LLM, checked by code)

The pipeline knows nothing about the database: it receives a KnowledgeBase
(past projects with their extractions and vectors) and returns a plain report.
The worker job `analyze_proposal` will load the knowledge base and the quota
counts from the database, call `analyze_idea` and save the report in the AI
tables (analyses, similar_matches, suggestions) once those tables exist.

Cost control: the closest project is always compared; the next ones only when
their cosine is at least COMPARE_MIN_COSINE. Suggestions only see projects that
are really similar (score at least SUGGESTION_MIN_SCORE and cosine at least
NO_SIMILAR_COSINE), so a new idea does not get reasons that name unrelated projects.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field

import numpy as np

from app.ai.classification import (
    CategorySdgSuggestion,
    QuotaWarning,
    quota_warnings,
    suggest_category_sdgs,
)
from app.ai.comparison import ProjectComparison, compare_with_project
from app.ai.embeddings import Embedder
from app.ai.extraction import (
    AbstractExtraction,
    IdeaProfile,
    abstract_search_text,
    extract_idea_profile,
    idea_search_text,
)
from app.ai.providers.base import LLMProvider, LLMUsage
from app.ai.scoring import ProjectScore, score_idea, score_project
from app.ai.search import InMemoryIndex
from app.ai.suggestions import CheckedSuggestion, PastProjectContext, suggest_features

TOP_K = 5
MAX_COMPARED = 3
COMPARE_MIN_COSINE = 0.0  # quality first (user rule 2026-11-29): always compare the top 3
SUGGESTION_MIN_SCORE = 40.0
# Below this cosine for the best hit, the report says no similar past project was found.
NO_SIMILAR_COSINE = 0.55


@dataclass
class PastProject:
    id: str
    title: str
    abstract: str
    extraction: AbstractExtraction


@dataclass
class KnowledgeBase:
    """Past projects plus their search index (built once, reused for every analysis)."""

    projects: dict[str, PastProject]
    index: InMemoryIndex

    @classmethod
    def build(
        cls,
        projects: list[PastProject],
        embedder: Embedder,
        vectors: np.ndarray | None = None,
    ) -> KnowledgeBase:
        texts = [abstract_search_text(p.title, p.extraction) for p in projects]
        if vectors is None:
            vectors = embedder.encode(texts)
        index = InMemoryIndex(ids=[p.id for p in projects], texts=texts, vectors=vectors)
        return cls(projects={p.id: p for p in projects}, index=index)


@dataclass
class QuotaContext:
    """This year's accepted counts and the admin's limits (from the database later)."""

    accepted_categories: dict[str, int] = field(default_factory=dict)
    accepted_sdgs: dict[int, int] = field(default_factory=dict)
    category_limits: dict[str, int] = field(default_factory=dict)
    sdg_limits: dict[int, int] = field(default_factory=dict)


@dataclass
class SimilarProject:
    project_id: str
    title: str
    cosine: float
    keyword_rank: int | None
    semantic_rank: int | None
    comparison: ProjectComparison | None  # None when not compared (to save cost)
    score: ProjectScore | None


@dataclass
class ReadinessReport:
    profile: IdeaProfile
    similar: list[SimilarProject]
    score: float
    band: str
    closest_project_id: str | None
    no_similar_project: bool
    classification: CategorySdgSuggestion
    quota_warnings: list[QuotaWarning]
    suggestions: list[CheckedSuggestion]
    usage: list[LLMUsage]

    @property
    def cost(self) -> float:
        return sum(u.cost for u in self.usage)

    def to_dict(self) -> dict:
        """JSON-ready form, for the API response and the analyses table."""
        return {
            "profile": self.profile.model_dump(),
            "score": self.score,
            "band": self.band,
            "closest_project_id": self.closest_project_id,
            "no_similar_project": self.no_similar_project,
            "similar": [asdict(s) for s in self.similar],
            "classification": self.classification.model_dump(),
            "quota_warnings": [{**asdict(w), "message": w.message} for w in self.quota_warnings],
            "suggestions": [
                {**c.suggestion.model_dump(), "shown": c.shown, "overlaps_with": c.overlaps_with}
                for c in self.suggestions
            ],
            "cost": round(self.cost, 6),
        }


def _cosine(embedder: Embedder, a: str, b: str) -> float | None:
    if not a.strip() or not b.strip():
        return None
    vectors = embedder.encode([a, b])
    return float(np.dot(vectors[0], vectors[1]))


def _problem_text(problem: str, objectives: list[str]) -> str:
    return " ".join([problem, *objectives]).strip()


def parallel_enabled() -> bool:
    """AI_PARALLEL=0 sends Claude calls strictly one after another (old behaviour)."""
    return os.getenv("AI_PARALLEL", "1").strip().lower() not in ("0", "false", "no", "off")


class _Done:
    """A finished call, shaped like a Future (used when parallel calls are off)."""

    def __init__(self, fn, args):
        try:
            self._value, self._error = fn(*args), None
        except Exception as error:  # noqa: BLE001 - re-raised by result()
            self._value, self._error = None, error

    def result(self):
        if self._error is not None:
            raise self._error
        return self._value


@contextmanager
def run_together(max_workers: int = 4):
    """run(fn, *args) starts fn at once in a thread pool (or runs it right away when
    AI_PARALLEL is off); .result() returns its value or raises its error."""
    if not parallel_enabled():
        yield lambda fn, *args: _Done(fn, args)
        return
    with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="ai-call") as pool:
        yield lambda fn, *args: pool.submit(fn, *args)


def analyze_idea(
    idea_text: str,
    form: dict[str, str] | None,
    kb: KnowledgeBase,
    provider: LLMProvider,
    embedder: Embedder,
    quota: QuotaContext | None = None,
    student_category: str = "",
    student_sdgs: list[int] | None = None,
) -> ReadinessReport:
    usage: list[LLMUsage] = []

    # F0: Idea Profile
    profile, u = extract_idea_profile(idea_text, form, provider)
    usage.append(u)

    # F1: retrieval
    query = idea_search_text(profile)
    hits = kb.index.search(query, embedder.encode_one(query), TOP_K)

    # F2-F5: the comparisons with the closest projects and the category/SDG suggestion
    # only need the profile, not each other, so they are sent to Claude at the same time
    # (same prompts, same inputs; results are put back in the same order as before)
    to_compare = [
        (rank, hit)
        for rank, hit in enumerate(hits)
        if rank < MAX_COMPARED and (rank == 0 or hit.cosine >= COMPARE_MIN_COSINE)
    ]

    def compare(hit):
        project = kb.projects[hit.id]
        return compare_with_project(
            profile, hit.id, project.title, project.abstract, project.extraction, provider
        )

    def classify():
        return suggest_category_sdgs(profile, student_category, student_sdgs, provider)

    with run_together() as run:
        comparing = {rank: run(compare, hit) for rank, hit in to_compare}
        classifying = run(classify)
        comparisons = {rank: job.result() for rank, job in comparing.items()}
        classification, classification_usage = classifying.result()

    similar: list[SimilarProject] = []
    for rank, hit in enumerate(hits):
        project = kb.projects[hit.id]
        comparison = score = None
        if rank in comparisons:
            comparison, u = comparisons[rank]
            if u:
                usage.append(u)
            score = score_project(
                comparison,
                problem_cosine=_cosine(
                    embedder,
                    _problem_text(profile.problem, profile.objectives),
                    _problem_text(project.extraction.problem, project.extraction.objectives),
                ),
                method_cosine=_cosine(embedder, profile.method, project.extraction.method),
                past_features=[f.name for f in project.extraction.features if not f.is_generic],
            )
        similar.append(
            SimilarProject(
                hit.id,
                project.title,
                hit.cosine,
                hit.keyword_rank,
                hit.semantic_rank,
                comparison,
                score,
            )
        )
    overall = score_idea([s.score for s in similar if s.score])

    usage.append(classification_usage)
    warnings: list[QuotaWarning] = []
    if quota:
        warnings = quota_warnings(
            classification.primary_category,
            classification.sdg_numbers,
            quota.accepted_categories,
            quota.accepted_sdgs,
            quota.category_limits,
            quota.sdg_limits,
        )

    # F6: suggestions, using only projects that are really similar
    related = [
        PastProjectContext(
            s.project_id, s.title, kb.projects[s.project_id].extraction, s.comparison
        )
        for s in similar
        if s.comparison
        and s.score
        and s.score.score >= SUGGESTION_MIN_SCORE
        and s.cosine >= NO_SIMILAR_COSINE
    ]
    suggestions, u = suggest_features(profile, related, embedder, provider)
    usage.append(u)

    return ReadinessReport(
        profile=profile,
        similar=similar,
        score=overall.score,
        band=overall.band,
        closest_project_id=overall.closest_project_id,
        no_similar_project=not hits or hits[0].cosine < NO_SIMILAR_COSINE,
        classification=classification,
        quota_warnings=warnings,
        suggestions=suggestions,
        usage=usage,
    )


# ── worker entry points (the registry imports these names from here) ──────────
# They live in app.ai.jobs, which needs the database; importing them lazily keeps
# this module free of database code.


def handle_process_abstract(db, job) -> None:
    from app.ai.jobs import handle_process_abstract as run

    run(db, job)


def handle_analyze_proposal(db, job) -> None:
    from app.ai.jobs import handle_analyze_proposal as run

    run(db, job)


def handle_generate_proposal(db, job) -> None:
    from app.ai.generation import handle_generate_proposal as run

    run(db, job)
