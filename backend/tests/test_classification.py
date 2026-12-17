"""Tests of the category/SDG suggestion plumbing and the quota warning (no LLM, no network)."""

from __future__ import annotations

from app.ai.classification import (
    CategorySdgSuggestion,
    SdgChoice,
    build_classification_message,
    quota_warnings,
    suggest_category_sdgs,
)
from app.ai.extraction import IdeaProfile
from app.ai.providers.mock_provider import MockProvider

LIMITS = {"E-Health": 10, "Internet of Things (IoT)": 5}
SDG_LIMITS = {3: 10, 9: 20, 4: 5}


def test_mock_suggestion_runs():
    suggestion, usage = suggest_category_sdgs(IdeaProfile.example(), provider=MockProvider())
    assert usage.model == "mock"
    assert suggestion.primary_category == "E-Health"
    assert suggestion.sdg_numbers == [3, 9]


def test_message_includes_student_choice_and_hides_keywords():
    message = build_classification_message(
        IdeaProfile.example(), "Internet of Things (IoT)", [3, 4]
    )
    assert "Category: Internet of Things (IoT)" in message
    assert "SDGs: 3, 4" in message
    assert "keywords" not in message
    assert "(not given)" in build_classification_message(IdeaProfile.example())


def test_repeated_sdgs_count_once():
    suggestion = CategorySdgSuggestion.example()
    suggestion.sdgs.append(SdgChoice(number=3, reason="again"))
    assert suggestion.sdg_numbers == [3, 9]


def test_no_warning_when_there_is_room():
    assert quota_warnings("E-Health", [3, 9], {"E-Health": 2}, {3: 1}, LIMITS, SDG_LIMITS) == []


def test_nearly_full_and_full():
    warnings = quota_warnings(
        "E-Health", [3, 4], {"E-Health": 8}, {3: 10, 4: 1}, LIMITS, SDG_LIMITS
    )
    assert [(w.name, w.level) for w in warnings] == [
        ("E-Health", "nearly_full"),
        ("SDG 3", "full"),
    ]
    assert warnings[0].message == "E-Health: 8 of 10 accepted, 2 places left."
    assert "no places left" in warnings[1].message


def test_every_sdg_counts_but_only_the_primary_category():
    warnings = quota_warnings(
        "Internet of Things (IoT)",
        [9, 4],
        {"Internet of Things (IoT)": 0},
        {9: 19, 4: 5},
        LIMITS,
        SDG_LIMITS,
    )
    assert {w.name for w in warnings} == {"SDG 9", "SDG 4"}


def test_missing_limit_never_warns():
    assert quota_warnings("Other", [17], {"Other": 99}, {17: 99}, LIMITS, SDG_LIMITS) == []


def test_limit_zero_means_closed():
    # The admin sets 0 to close a category or SDG for the year: it is full, not "no limit".
    warnings = quota_warnings("Graphics Animation", [8], {}, {}, {"Graphics Animation": 0}, {8: 0})
    assert [(w.name, w.level) for w in warnings] == [
        ("Graphics Animation", "full"),
        ("SDG 8", "full"),
    ]
    assert warnings[0].message == (
        "Graphics Animation: closed this year (limit 0). Consider a backup idea."
    )


def test_ai_categories_match_the_seeded_categories_table():
    from typing import get_args

    from app.ai.extraction import Category, SecondaryCategory
    from app.core.seed_data import CATEGORY_NAMES

    assert list(get_args(Category)) == list(CATEGORY_NAMES.values())
    assert list(get_args(SecondaryCategory)) == ["None", *CATEGORY_NAMES.values()]


def test_old_short_category_names_are_still_read():
    data = CategorySdgSuggestion.example().model_dump()
    data["primary_category"] = "IoT"
    data["secondary_category"] = "AI and Big Data"
    suggestion = CategorySdgSuggestion.model_validate(data)
    assert suggestion.primary_category == "Internet of Things (IoT)"
    assert suggestion.secondary_category == "Artificial Intelligence and Big Data"
