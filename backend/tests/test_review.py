"""Recommendation rules of the admin reviewer (pure code, no database)."""

from __future__ import annotations

from app.ai.classification import QuotaWarning, quota_warnings
from app.ai.review import SameBatchMatch, recommend


def quota(kind, name, accepted, limit, level):
    return QuotaWarning(kind, name, accepted, limit, level)


def test_safe_idea_is_recommended_for_acceptance():
    rec = recommend(22, "safe", "ToothScan AI", False, [], [])
    assert rec.label == "accept" and rec.text == "Accept"
    assert "highest 22/100" in rec.reasons[0] and "'ToothScan AI'" in rec.reasons[0]
    assert recommend(0, "safe", None, True, [], []).reasons[0].startswith("No closely related")


def test_similarity_bands():
    rec = recommend(55, "warning", "LegalEase", False, [], [])
    assert rec.label == "accept_with_modifications" and "55/100" in rec.reasons[0]
    rec = recommend(81, "high_risk", "SmileScan", False, [], [])
    assert rec.label == "major_revision" and "'SmileScan'" in rec.reasons[0]


def test_quota_rules():
    full_category = quota("category", "E-Health", 15, 15, "full")
    full_sdg = quota("sdg", "SDG 3", 10, 10, "full")
    nearly = quota("sdg", "SDG 9", 4, 5, "nearly_full")
    assert recommend(10, "safe", None, True, [full_category], []).label == "major_revision"
    rec = recommend(10, "safe", None, True, [full_sdg, nearly], [])
    assert rec.label == "accept_with_modifications"
    assert "drop or replace" in rec.reasons[0]
    assert rec.notes and "SDG 9" in rec.notes[0]  # nearly full is only a note


def test_closed_category_gives_major_revision():
    # Limit 0 = the admin closed the category: same as a full category.
    warnings = quota_warnings("Graphics Animation", [9], {}, {}, {"Graphics Animation": 0}, {})
    rec = recommend(10, "safe", None, True, warnings, [])
    assert rec.label == "major_revision"
    assert "closed this year" in rec.reasons[0]


def test_same_batch_duplicate_and_similar():
    dup = SameBatchMatch(7, "Dental AI", "Team B", "submitted", 0.91)
    similar = SameBatchMatch(8, "Clinic app", "Team C", "analyzed", 0.74)
    rec = recommend(10, "safe", None, True, [], [dup, similar])
    assert rec.label == "accept_with_modifications"
    assert "Possible duplicate" in rec.reasons[0] and "Team B" in rec.reasons[0]
    assert "Similar idea in this batch" in rec.notes[0]


def test_the_most_serious_reason_comes_first_and_never_disapproved():
    full_sdg = quota("sdg", "SDG 3", 10, 10, "full")
    rec = recommend(90, "high_risk", "SmileScan", False, [full_sdg], [])
    assert rec.label == "major_revision"
    assert rec.reasons[0].startswith("Very similar") and rec.reasons[1].startswith("SDG quota")
    assert rec.to_dict()["text"] == "Major Revision"


def test_many_same_batch_duplicates_make_one_short_reason():
    dups = [SameBatchMatch(i, f"Idea {i}", f"Team {i}", "generated", 0.95) for i in range(5)]
    sims = [
        SameBatchMatch(10 + i, f"Near {i}", f"Team {10 + i}", "analyzed", 0.74) for i in range(4)
    ]
    rec = recommend(20, "safe", None, True, [], dups + sims)
    dup_reasons = [r for r in rec.reasons if "Possible duplicate" in r]
    assert len(dup_reasons) == 1
    assert "5 other proposals" in dup_reasons[0] and "and 2 more" in dup_reasons[0]
    assert "Idea 3" not in dup_reasons[0]  # only the first three are named
    assert sum("Similar idea in this batch" in n for n in rec.notes) == 3
    assert "1 more similar ideas in this batch." in rec.notes
