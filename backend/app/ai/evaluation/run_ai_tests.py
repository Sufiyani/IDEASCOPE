"""AI test: does the search find the right past projects?

Uses the cleaned Batch 2022F data (49 projects). The data stays outside the
repository; pass its path with --data or the IDEASCOPE_DATA variable.

Test 1, known similar groups: some past projects are about the same topic
(three legal AI projects, two dental AI projects, ...). Each one is used as a
query, and the search must return its group partners in the top 5.

Test 2, short ideas: short student-style ideas (some in Roman Urdu) must find
the right group, and an idea unlike any past project must get a low similarity.
These ideas are a first smoke test written by Claude; the team's own test
reports with expected answers replace them later. "top-5" counts an idea as right
when a correct project is anywhere in the top 5; "top-1" only when it is first.

With --extractions, the tests also run on the "enriched" text built from the
LLM extraction (problem, method, users and core features). With --idea-profiles
as well, each short idea is first turned into an English Idea Profile by the LLM
(cached in ~/.cache/ideascope/idea_profiles_test.json, so it is paid for once)
and searched with the same kind of text. The summary also shows how far apart
the scores of right matches and of the unrelated idea are, which decides whether
a "no similar project" threshold can work.

Run from backend/:
    python -m app.ai.evaluation.run_ai_tests \
        --data ../../FYP_DATA_FOR_PROJECT/cleaned/projects_2022F.json \
        --extractions ~/.cache/ideascope/extractions_2022F.json --idea-profiles
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from app.ai.embeddings import get_embedder
from app.ai.extraction import (
    AbstractExtraction,
    IdeaProfile,
    abstract_search_text,
    extract_idea_profile,
    idea_search_text,
)
from app.ai.providers.factory import get_provider
from app.ai.search import InMemoryIndex

TOP_K = 5

SIMILAR_GROUPS = {
    "legal AI": ["2022F-26", "2022F-30", "2022F-44"],
    "dental AI": ["2022F-05", "2022F-38"],
    "skin AI": ["2022F-18", "2022F-43"],
    "medical image detection": ["2022F-39", "2022F-40"],
    "ERP": ["2022F-10", "2022F-47"],
    "jobs and career": ["2022F-12", "2022F-27"],
}

SHORT_IDEAS = [
    ("An AI app that detects tooth diseases from dental X-ray images", "dental AI"),
    ("Daant ki bimariyan X-ray se pehchanne wali AI app", "dental AI"),
    ("AI assistant that reads contracts and highlights risky clauses for lawyers", "legal AI"),
    ("Pakistani qanoon ke sawalon ka jawab dene wala chatbot", "legal AI"),
    ("Mobile app that diagnoses skin diseases from a photo of the skin", "skin AI"),
    ("Job applications track karne aur resume behtar karne wala AI system", "jobs and career"),
    ("Deep learning model that detects lung disease from chest X-rays", "medical image detection"),
    ("Online system to book cricket ground slots in Karachi", None),
]

# Below this cosine similarity, a top match is treated as "no similar project".
LOW_SIMILARITY = 0.55


def load_projects(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["projects"]


def project_text(project: dict) -> str:
    return f"{project['title']}. {project['abstract']}"


def enriched_text(project: dict, extraction: dict) -> str:
    fields = {key: value for key, value in extraction.items() if key != "title"}
    return abstract_search_text(project["title"], AbstractExtraction.model_validate(fields))


def profile_ideas(ideas: list[str]) -> list[str]:
    """Search texts of the short ideas after turning each into an Idea Profile (cached)."""
    cache = Path.home() / ".cache" / "ideascope" / "idea_profiles_test.json"
    profiles = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    provider = get_provider()
    for idea in ideas:
        if idea not in profiles:
            if provider.name == "mock":
                raise SystemExit("--idea-profiles needs LLM_PROVIDER=claude for uncached ideas")
            profile, usage = extract_idea_profile(idea, provider=provider)
            profiles[idea] = profile.model_dump()
            print(f"  profiled (${usage.cost:.4f}): {idea[:50]} -> {profile.summary[:60]}")
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
    return [idea_search_text(IdeaProfile.model_validate(profiles[idea])) for idea in ideas]


def cached_vectors(texts: list[str]) -> np.ndarray:
    """Embedding 49 abstracts takes a while on CPU; reuse them while the texts are unchanged."""
    key = hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()[:16]
    model = (
        os.getenv("EMBEDDING_PROVIDER", "real")
        + "-"
        + os.getenv("EMBEDDING_MODEL", "bge-m3").replace("/", "_")
    )
    cache = Path.home() / ".cache" / "ideascope" / f"vectors-{model}-{key}.npy"
    if cache.exists():
        return np.load(cache)
    vectors = get_embedder().encode(texts)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, vectors)
    return vectors


def run_mode(projects: list[dict], texts: list[str], idea_queries: list[str] | None = None) -> dict:
    titles = {p["id"]: p["title"] for p in projects}
    index = InMemoryIndex(
        ids=[p["id"] for p in projects], texts=texts, vectors=cached_vectors(texts)
    )
    embedder = get_embedder()
    position = {p["id"]: i for i, p in enumerate(projects)}

    # ---- Test 1: known similar groups ----
    print("TEST 1: each project must find its group partners in the top 5")
    expected_total = found_total = 0
    reciprocal_ranks = []
    for group, members in SIMILAR_GROUPS.items():
        for query_id in members:
            query = texts[position[query_id]]
            hits = index.search(
                query, index.vectors[position[query_id]], TOP_K, exclude_ids={query_id}
            )
            ranked = [h.id for h in hits]
            partners = [m for m in members if m != query_id]
            found = [m for m in partners if m in ranked]
            expected_total += len(partners)
            found_total += len(found)
            first = min((ranked.index(m) + 1 for m in found), default=None)
            reciprocal_ranks.append(1 / first if first else 0.0)
            mark = "OK " if len(found) == len(partners) else ("HALF" if found else "MISS")
            print(
                f"  [{mark}] {group:24} {titles[query_id][:38]:38} -> partner rank {first or '-'}"
            )
    recall = found_total / expected_total
    mrr = sum(reciprocal_ranks) / len(reciprocal_ranks)
    print(f"  Recall@5 = {recall:.2f}   MRR = {mrr:.2f}\n")

    # ---- Test 2: short ideas ----
    print("TEST 2: short ideas (some in Roman Urdu)")
    idea_ok = idea_top1 = 0
    right_scores, unrelated_scores = [], []
    queries = idea_queries or [idea for idea, _ in SHORT_IDEAS]
    for (idea, group), query in zip(SHORT_IDEAS, queries):
        hits = index.search(query, embedder.encode_one(query), TOP_K)
        top = hits[0]
        if group is None:
            ok = top1 = top.cosine < LOW_SIMILARITY
            unrelated_scores.append(top.cosine)
            detail = f"top similarity {top.cosine:.2f} (should be < {LOW_SIMILARITY})"
        else:
            ranked = [h.id for h in hits]
            ok = any(m in ranked for m in SIMILAR_GROUPS[group])
            top1 = top.id in SIMILAR_GROUPS[group]
            right_scores += [h.cosine for h in hits if h.id in SIMILAR_GROUPS[group]][:1]
            detail = f"top: {titles[top.id][:34]} ({top.cosine:.2f})"
        idea_ok += ok
        idea_top1 += top1
        mark = "OK " if top1 else ("TOP5" if ok else "MISS")
        print(f"  [{mark}] {idea[:52]:52} {detail}")
    print(f"  top-5: {idea_ok}/{len(SHORT_IDEAS)}   top-1: {idea_top1}/{len(SHORT_IDEAS)}")
    gap = min(right_scores) - max(unrelated_scores)
    print(
        f"  weakest right match {min(right_scores):.2f}, unrelated idea {max(unrelated_scores):.2f}"
        f" -> gap {gap:+.2f} (a threshold needs a positive gap)\n"
    )

    return {
        "recall_at_5": recall,
        "mrr": mrr,
        "ideas_top5": idea_ok,
        "ideas_top1": idea_top1,
        "ideas_total": len(SHORT_IDEAS),
        "gap": gap,
    }


def run(data_path: Path, extractions_path: Path | None = None, idea_profiles: bool = False) -> dict:
    projects = load_projects(data_path)
    print(f"\nLoaded {len(projects)} projects from {data_path}")
    results = {}
    print("\n===== MODE: raw abstracts =====\n")
    results["abstract"] = run_mode(projects, [project_text(p) for p in projects])

    if extractions_path:
        extractions = json.loads(extractions_path.read_text(encoding="utf-8"))
        texts = [
            enriched_text(p, extractions[p["id"]]) if p["id"] in extractions else project_text(p)
            for p in projects
        ]
        missing = sum(p["id"] not in extractions for p in projects)
        print(f"===== MODE: enriched by extraction ({missing} projects without extraction) =====\n")
        results["enriched"] = run_mode(projects, texts)

        if idea_profiles:
            print("===== MODE: enriched + ideas turned into Idea Profiles =====\n")
            queries = profile_ideas([idea for idea, _ in SHORT_IDEAS])
            results["profiles"] = run_mode(projects, texts, queries)

    print("SUMMARY")
    for mode, r in results.items():
        print(
            f"  {mode:9} Recall@5 {r['recall_at_5']:.2f}  MRR {r['mrr']:.2f}  "
            f"ideas top-5 {r['ideas_top5']}/{r['ideas_total']}  "
            f"top-1 {r['ideas_top1']}/{r['ideas_total']}  gap {r['gap']:+.2f}"
        )
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data", default=os.getenv("IDEASCOPE_DATA"), help="path to projects_2022F.json"
    )
    parser.add_argument("--extractions", help="path to extractions_2022F.json (optional)")
    parser.add_argument(
        "--idea-profiles", action="store_true", help="also test ideas as Idea Profiles (LLM)"
    )
    args = parser.parse_args()
    if not args.data:
        parser.error("give --data or set IDEASCOPE_DATA")
    if args.idea_profiles and not args.extractions:
        parser.error("--idea-profiles needs --extractions")
    extractions = Path(args.extractions).expanduser() if args.extractions else None
    run(Path(args.data), extractions, args.idea_profiles)


if __name__ == "__main__":
    main()
