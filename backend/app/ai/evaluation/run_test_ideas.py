"""Run the full analysis on the test ideas (test_ideas.json) and check the expected answers.

Per idea: Idea Profile (idea text + form) -> search top 5 -> feature comparison
-> similarity score. Two checks:
- search: every expected related project is in the top 5 (ideas with no related
  project pass when the score band is right);
- band: the idea's risk band is one of the expected bands.

The top 3 projects are always compared (same rule as the pipeline). Profiles and
comparisons are cached in ~/.cache/ideascope/; the cache key includes a hash of
the prompt and the effort, so a changed prompt is paid for once again.

Run from backend/:
    python -m app.ai.evaluation.run_test_ideas \\
        --data ../../FYP_DATA_FOR_PROJECT/cleaned/projects_2022F.json \\
        --extractions ~/.cache/ideascope/extractions_2022F.json [--ids T01 T02]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path

from app.ai import comparison as comparison_module
from app.ai.comparison import compare_with_project
from app.ai.embeddings import get_embedder
from app.ai.evaluation.run_ai_tests import cached_vectors, enriched_text
from app.ai.evaluation.run_comparison import cosine, load_comparison, problem_text
from app.ai.extraction import (
    AbstractExtraction,
    IdeaProfile,
    extract_idea_profile,
    idea_search_text,
)
from app.ai.providers.factory import get_provider
from app.ai.scoring import score_idea, score_project
from app.ai.search import InMemoryIndex

TEST_FILE = Path(__file__).parent / "test_ideas.json"
CACHE_DIR = Path.home() / ".cache" / "ideascope"
PROFILE_CACHE = CACHE_DIR / "test_idea_profiles.json"
COMPARISON_CACHE = CACHE_DIR / "test_idea_comparisons.json"
TOP_K = 5
MAX_COMPARED = 3


def code_version(prompt_file: str, effort: str) -> str:
    """Hash of what decides an LLM answer: its prompt text and effort level.

    Only that prompt counts, so editing another prompt (for example the proposal
    writer's) does not invalidate the cached comparisons and profiles.
    """
    prompt = (Path(comparison_module.__file__).parent / "prompts" / prompt_file).read_text(
        encoding="utf-8"
    )
    return hashlib.sha256(f"{prompt}|{effort}".encode()).hexdigest()[:8]


PROFILE_VERSION = code_version("idea_profile.md", "medium")
COMPARISON_VERSION = code_version("feature_comparison.md", "medium")


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def idea_key(idea: dict) -> str:
    """Changes when the idea text or form changes, so an edited idea is profiled again."""
    content = json.dumps([idea["text"], idea["form"]], ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:10]
    return f"{idea['id']}-{digest}-p{PROFILE_VERSION}"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=os.getenv("IDEASCOPE_DATA"))
    parser.add_argument("--extractions", required=True)
    parser.add_argument(
        "--ids", nargs="+", help="only these ids or id prefixes, e.g. T01 G (all G ideas)"
    )
    args = parser.parse_args()
    if not args.data:
        parser.error("give --data or set IDEASCOPE_DATA")

    projects = json.loads(Path(args.data).read_text(encoding="utf-8"))["projects"]
    extractions = json.loads(Path(args.extractions).expanduser().read_text(encoding="utf-8"))
    ideas = json.loads(TEST_FILE.read_text(encoding="utf-8"))["ideas"]
    if args.ids:
        ideas = [i for i in ideas if any(i["id"].startswith(x) for x in args.ids)]
    by_id = {p["id"]: p for p in projects}

    provider = get_provider()
    use_cache = provider.name != "mock"
    profiles = load_json(PROFILE_CACHE) if use_cache else {}
    comparisons = load_json(COMPARISON_CACHE) if use_cache else {}

    texts = [enriched_text(p, extractions[p["id"]]) for p in projects]
    index = InMemoryIndex(
        ids=[p["id"] for p in projects], texts=texts, vectors=cached_vectors(texts)
    )
    embedder = get_embedder()
    print(f"Provider: {provider.name}   ideas: {len(ideas)}\n")

    total_cost = 0.0
    rows = []
    for idea in ideas:
        key = idea_key(idea)
        if key in profiles:
            profile = IdeaProfile.model_validate(profiles[key])
        else:
            profile, usage = extract_idea_profile(idea["text"], idea["form"], provider)
            total_cost += usage.cost
            if use_cache:
                profiles[key] = profile.model_dump()
                save_json(PROFILE_CACHE, profiles)

        query = idea_search_text(profile)
        hits = index.search(query, embedder.encode_one(query), TOP_K)
        compared = hits[:MAX_COMPARED]

        project_scores = []
        for hit in compared:
            extraction = AbstractExtraction.model_validate(
                {k: v for k, v in extractions[hit.id].items() if k != "title"}
            )
            ckey = f"{key}||{hit.id}||c{COMPARISON_VERSION}"
            if ckey in comparisons:
                comparison = load_comparison(comparisons[ckey])
            else:
                project = by_id[hit.id]
                comparison, usage = compare_with_project(
                    profile, hit.id, project["title"], project["abstract"], extraction, provider
                )
                if usage:
                    total_cost += usage.cost
                if use_cache:
                    comparisons[ckey] = asdict(comparison)
                    save_json(COMPARISON_CACHE, comparisons)
            project_scores.append(
                score_project(
                    comparison,
                    problem_cosine=cosine(
                        embedder,
                        problem_text(profile.problem, profile.objectives),
                        problem_text(extraction.problem, extraction.objectives),
                    ),
                    method_cosine=cosine(embedder, profile.method, extraction.method),
                    past_features=[f.name for f in extraction.features if not f.is_generic],
                )
            )

        overall = score_idea(project_scores)
        top_ids = [h.id for h in hits]
        expected = idea["expected"]
        search_ok = all(r in top_ids for r in expected["related"])
        band_ok = overall.band in expected["bands"]
        core = sum(not f.is_generic for f in profile.features)
        rows.append((idea, search_ok, band_ok))

        print(f"{idea['id']} [{idea['kind']}, {idea['language']}] {idea['form']['title']}")
        print(f"   profile: {core} core / {len(profile.features) - core} generic features")
        for rank, hit in enumerate(hits, start=1):
            mark = "*" if hit.id in expected["related"] else " "
            score = next((p for p in project_scores if p.project_id == hit.id), None)
            score_text = f"score {score.score:5.1f} {score.band}" if score else "(not compared)"
            print(
                f"   {rank}.{mark} {by_id[hit.id]['title'][:46]:46} cos {hit.cosine:.2f}  {score_text}"
            )
        print(
            f"   => IDEA SCORE {overall.score:.1f} {overall.band:9}  expected {'/'.join(expected['bands'])}"
            f"  | search {'OK' if search_ok else 'MISS'}  band {'OK' if band_ok else 'WRONG'}\n"
        )

    print("SUMMARY")
    print(
        f"   search OK: {sum(r[1] for r in rows)}/{len(rows)}   band OK: {sum(r[2] for r in rows)}/{len(rows)}"
    )
    for kind in dict.fromkeys(r[0]["kind"] for r in rows):
        group = [r for r in rows if r[0]["kind"] == kind]
        if group:
            print(f"   {kind:15} band OK {sum(r[2] for r in group)}/{len(group)}")
    print(f"\nTotal cost this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
