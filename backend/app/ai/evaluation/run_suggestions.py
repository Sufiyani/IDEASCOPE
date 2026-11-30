"""Feature suggestions for test ideas, using the profiles and comparisons cached by run_test_ideas.

Output is printed for a person to judge (are the suggestions new, realistic and
within the constraints?). Answers are cached in
~/.cache/ideascope/test_idea_suggestions.json.

Run from backend/:
    python -m app.ai.evaluation.run_suggestions \\
        --extractions ~/.cache/ideascope/extractions_2022F.json --ids G02 G08 G13
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.ai.embeddings import get_embedder
from app.ai.evaluation.run_comparison import load_comparison
from app.ai.evaluation.run_test_ideas import (
    CACHE_DIR,
    COMPARISON_CACHE,
    PROFILE_CACHE,
    TEST_FILE,
    idea_key,
    load_json,
    save_json,
)
from app.ai.extraction import AbstractExtraction, IdeaProfile
from app.ai.providers.factory import get_provider
from app.ai.suggestions import (
    PastProjectContext,
    SuggestionList,
    check_overlaps,
    suggest_features,
)

CACHE = CACHE_DIR / "test_idea_suggestions.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--extractions", required=True)
    parser.add_argument("--ids", nargs="+", required=True, help="ids or id prefixes")
    args = parser.parse_args()

    extractions = json.loads(Path(args.extractions).expanduser().read_text(encoding="utf-8"))
    ideas = json.loads(TEST_FILE.read_text(encoding="utf-8"))["ideas"]
    ideas = [i for i in ideas if any(i["id"].startswith(x) for x in args.ids)]
    profiles = load_json(PROFILE_CACHE)
    comparisons = load_json(COMPARISON_CACHE)
    provider = get_provider()
    cache = load_json(CACHE) if provider.name != "mock" else {}
    embedder = get_embedder()
    print(f"Provider: {provider.name}\n")

    total_cost = 0.0
    for idea in ideas:
        key = idea_key(idea)
        if key not in profiles:
            print(f"{idea['id']}: no cached profile, run run_test_ideas first\n")
            continue
        profile = IdeaProfile.model_validate(profiles[key])
        past = []
        for ckey, data in comparisons.items():
            if ckey.startswith(f"{key}||"):
                project_id = ckey.split("||")[1]
                fields = {k: v for k, v in extractions[project_id].items() if k != "title"}
                past.append(
                    PastProjectContext(
                        project_id,
                        extractions[project_id]["title"],
                        AbstractExtraction.model_validate(fields),
                        load_comparison(data),
                    )
                )

        if key in cache:
            answer = SuggestionList.model_validate(cache[key])
            checked = check_overlaps(answer.suggestions, past, embedder)
        else:
            checked, usage = suggest_features(profile, past, embedder, provider)
            total_cost += usage.cost
            if provider.name != "mock":
                cache[key] = SuggestionList(
                    suggestions=[c.suggestion for c in checked]
                ).model_dump()
                save_json(CACHE, cache)

        print(f"{idea['id']} {idea['form']['title']}")
        print(f"   constraints: {'; '.join(profile.constraints) or '-'}")
        print(f"   compared with: {', '.join(p.title[:35] for p in past)}")
        for c in checked:
            s = c.suggestion
            flag = "" if c.shown else f"  [HIDDEN: too close to {c.overlaps_with}]"
            related = f" (changes: {s.related_feature})" if s.related_feature else ""
            print(f"   - [{s.type}, {s.difficulty}] {s.title}{related}{flag}")
            print(f"       {s.description}")
            print(f"       why: {s.reason}")
            print(f"       resources: {', '.join(s.resources) or '-'} | risk: {s.risk}")
            print(f"       closest past feature cosine {c.overlap_cosine:.2f}")
        print()
    print(f"Total cost this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
