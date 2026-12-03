"""Run search + feature comparison + similarity score on the test ideas.

For each short test idea (its Idea Profile is read from the cache made by
run_ai_tests --idea-profiles), the search finds the top past projects, the LLM
compares the idea's core features with each, and code computes the score.

LLM answers are cached in ~/.cache/ideascope/comparisons_test.json, so a pair is
paid for once. With LLM_PROVIDER=mock nothing is cached and every answer is the
mock example (useful only to check that the pipeline runs).

Run from backend/:
    python -m app.ai.evaluation.run_comparison \\
        --data ../../FYP_DATA_FOR_PROJECT/cleaned/projects_2022F.json \\
        --extractions ~/.cache/ideascope/extractions_2022F.json --ideas 0 3 7 --top 3
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

import numpy as np

from app.ai.comparison import ProjectComparison, compare_with_project
from app.ai.embeddings import get_embedder
from app.ai.evaluation.run_ai_tests import SHORT_IDEAS, cached_vectors, enriched_text
from app.ai.extraction import AbstractExtraction, IdeaProfile, idea_search_text
from app.ai.providers.factory import get_provider
from app.ai.scoring import score_idea, score_project
from app.ai.search import InMemoryIndex

CACHE_DIR = Path.home() / ".cache" / "ideascope"
PROFILES = CACHE_DIR / "idea_profiles_test.json"
COMPARISONS = CACHE_DIR / "comparisons_test.json"
MARK = {"matched": "MATCH", "partial": "PART ", "not_mentioned": "  -  "}


def problem_text(problem: str, objectives: list[str]) -> str:
    return " ".join([problem, *objectives]).strip()


def cosine(embedder, a: str, b: str) -> float | None:
    """Cosine of two texts, or None when either is empty (the dimension is then skipped)."""
    if not a.strip() or not b.strip():
        return None
    vectors = embedder.encode([a, b])
    return float(np.dot(vectors[0], vectors[1]))


def load_comparison(data: dict) -> ProjectComparison:
    from app.ai.comparison import CheckedMatch

    return ProjectComparison(**{**data, "matches": [CheckedMatch(**m) for m in data["matches"]]})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=os.getenv("IDEASCOPE_DATA"))
    parser.add_argument("--extractions", required=True)
    parser.add_argument("--ideas", nargs="+", type=int, help="indexes into SHORT_IDEAS")
    parser.add_argument("--top", type=int, default=3, help="past projects compared per idea")
    args = parser.parse_args()
    if not args.data:
        parser.error("give --data or set IDEASCOPE_DATA")

    projects = json.loads(Path(args.data).read_text(encoding="utf-8"))["projects"]
    extractions = json.loads(Path(args.extractions).expanduser().read_text(encoding="utf-8"))
    profiles = json.loads(PROFILES.read_text(encoding="utf-8")) if PROFILES.exists() else {}
    cache = json.loads(COMPARISONS.read_text(encoding="utf-8")) if COMPARISONS.exists() else {}
    by_id = {p["id"]: p for p in projects}

    texts = [enriched_text(p, extractions[p["id"]]) for p in projects]
    index = InMemoryIndex(
        ids=[p["id"] for p in projects], texts=texts, vectors=cached_vectors(texts)
    )
    embedder = get_embedder()
    provider = get_provider()
    print(f"Provider: {provider.name}\n")

    total_cost = 0.0
    chosen = args.ideas if args.ideas is not None else range(len(SHORT_IDEAS))
    for i in chosen:
        idea, expected_group = SHORT_IDEAS[i]
        if idea not in profiles:
            print(f"[{i}] no cached Idea Profile; run run_ai_tests --idea-profiles first\n")
            continue
        profile = IdeaProfile.model_validate(profiles[idea])
        query = idea_search_text(profile)
        hits = index.search(query, embedder.encode_one(query), args.top)
        print(f"[{i}] {idea}")
        print(f"     expected: {expected_group or 'nothing similar'}")

        project_scores = []
        for hit in hits:
            project = by_id[hit.id]
            extraction = AbstractExtraction.model_validate(
                {k: v for k, v in extractions[hit.id].items() if k != "title"}
            )
            key = f"{idea}||{hit.id}"
            if key in cache and provider.name != "mock":
                comparison = load_comparison(cache[key])
            else:
                comparison, usage = compare_with_project(
                    profile, hit.id, project["title"], project["abstract"], extraction, provider
                )
                if usage:
                    total_cost += usage.cost
                if provider.name != "mock":
                    cache[key] = asdict(comparison)
                    COMPARISONS.parent.mkdir(parents=True, exist_ok=True)
                    COMPARISONS.write_text(
                        json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8"
                    )

            result = score_project(
                comparison,
                problem_cosine=cosine(
                    embedder,
                    problem_text(profile.problem, profile.objectives),
                    problem_text(extraction.problem, extraction.objectives),
                ),
                method_cosine=cosine(embedder, profile.method, extraction.method),
                past_features=[f.name for f in extraction.features if not f.is_generic],
            )
            project_scores.append(result)
            dims = "  ".join(
                f"{name} {'-' if value is None else f'{value:.2f}'}"
                for name, value in result.dimensions.items()
            )
            print(f"     -> {project['title'][:50]:50} score {result.score:5.1f} {result.band}")
            print(f"        {dims}")
            for m in comparison.matches:
                note = "" if m.status == m.llm_status else f" (LLM said {m.llm_status})"
                evidence = f' "{m.evidence[:60]}"' if m.evidence else ""
                print(f"        [{MARK[m.status]}] {m.feature_name[:40]:40}{evidence}{note}")

        overall = score_idea(project_scores)
        closest = by_id[overall.closest_project_id]["title"] if overall.closest_project_id else "-"
        print(f"     IDEA SCORE {overall.score:.1f} ({overall.band}), closest: {closest[:50]}\n")

    print(f"Total cost this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
