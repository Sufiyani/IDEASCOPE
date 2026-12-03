"""Suggest category and SDGs for the test ideas whose Idea Profile is already cached.

There are no official labels for these ideas, so the output is printed for a
person to judge. A few ideas get a deliberately questionable "students' own
choice" to check that the LLM keeps a supported choice and explains a change.
Answers are cached in ~/.cache/ideascope/test_idea_classifications.json.

Run from backend/ (after run_test_ideas has cached the profiles):
    python -m app.ai.evaluation.run_classification --ids G
"""

from __future__ import annotations

import argparse
import json

from app.ai.classification import CategorySdgSuggestion, suggest_category_sdgs
from app.ai.evaluation.run_test_ideas import (
    CACHE_DIR,
    PROFILE_CACHE,
    TEST_FILE,
    idea_key,
    load_json,
    save_json,
)
from app.ai.extraction import IdeaProfile
from app.ai.providers.factory import get_provider

CACHE = CACHE_DIR / "test_idea_classifications.json"

# (category, SDGs) as students might tick them: one sensible, two questionable.
STUDENT_CHOICES = {
    "G08": ("AR and VR", [4]),  # questionable: no AR/VR or education in VisionAid
    "G11": ("IoT", [6]),  # sensible: water sensors, clean water
    "G19": ("E-Commerce", [8, 9, 16]),  # questionable: a meeting tool is not e-commerce
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", nargs="+", default=["G"], help="ids or id prefixes")
    args = parser.parse_args()

    ideas = json.loads(TEST_FILE.read_text(encoding="utf-8"))["ideas"]
    ideas = [i for i in ideas if any(i["id"].startswith(x) for x in args.ids)]
    profiles = load_json(PROFILE_CACHE)
    provider = get_provider()
    cache = load_json(CACHE) if provider.name != "mock" else {}
    print(f"Provider: {provider.name}\n")

    total_cost = 0.0
    for idea in ideas:
        key = idea_key(idea)
        if key not in profiles:
            print(f"{idea['id']}: no cached profile, run run_test_ideas first")
            continue
        category, sdgs = STUDENT_CHOICES.get(idea["id"], ("", []))
        ckey = f"{key}|{category}|{sdgs}"
        if ckey in cache:
            result = CategorySdgSuggestion.model_validate(cache[ckey])
        else:
            result, usage = suggest_category_sdgs(
                IdeaProfile.model_validate(profiles[key]), category, sdgs, provider
            )
            total_cost += usage.cost
            if provider.name != "mock":
                cache[ckey] = result.model_dump()
                save_json(CACHE, cache)

        secondary = "" if result.secondary_category == "None" else f" + {result.secondary_category}"
        print(f"{idea['id']} {idea['form']['title']}")
        if category or sdgs:
            print(f"   students chose: {category}, SDGs {sdgs}")
        print(f"   category: {result.primary_category}{secondary}  ({result.category_reason})")
        for choice in result.sdgs:
            print(f"   SDG {choice.number:2}: {choice.reason}")
        if result.student_choice_note:
            print(f"   note to students: {result.student_choice_note}")
        print()
    print(f"Total cost this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
