"""
IdeaScope – Data normalization utilities.
Owner: Member 3 (Sarmad Arshad)

Normalizes SDG text to numbers, project type strings, etc.
"""

from __future__ import annotations

import re

# SDG text patterns → numbers
SDG_PATTERNS = {
    1: ["no poverty", "sdg 1", "goal 1"],
    2: ["zero hunger", "sdg 2", "goal 2"],
    3: ["good health", "well-being", "sdg 3", "goal 3"],
    4: ["quality education", "sdg 4", "goal 4"],
    5: ["gender equality", "sdg 5", "goal 5"],
    6: ["clean water", "sanitation", "sdg 6", "goal 6"],
    7: ["affordable", "clean energy", "sdg 7", "goal 7"],
    8: ["decent work", "economic growth", "sdg 8", "goal 8"],
    9: ["industry", "innovation", "infrastructure", "sdg 9", "goal 9"],
    10: ["reduced inequalities", "sdg 10", "goal 10"],
    11: ["sustainable cities", "communities", "sdg 11", "goal 11"],
    12: ["responsible consumption", "production", "sdg 12", "goal 12"],
    13: ["climate action", "sdg 13", "goal 13"],
    14: ["life below water", "sdg 14", "goal 14"],
    15: ["life on land", "sdg 15", "goal 15"],
    16: ["peace", "justice", "strong institutions", "sdg 16", "goal 16"],
    17: ["partnerships", "goals", "sdg 17", "goal 17"],
}


def normalize_sdg_text(text: str) -> list[int]:
    """
    Extract SDG numbers from text.

    Args:
        text: Text containing SDG mentions (e.g., "SDG 3, Good Health").

    Returns:
        List of SDG numbers (1-17), deduplicated.
    """
    if not text:
        return []

    text_lower = text.lower()
    found_sdgs = set()

    # First, check for explicit "SDG N" or "Goal N" patterns
    for match in re.finditer(r"\b(?:sdg|goal)\s*(\d{1,2})\b", text_lower):
        num = int(match.group(1))
        if 1 <= num <= 17:
            found_sdgs.add(num)

    # Then check for keyword patterns
    for sdg_num, patterns in SDG_PATTERNS.items():
        for pattern in patterns:
            if pattern in text_lower:
                found_sdgs.add(sdg_num)

    return sorted(found_sdgs)


def normalize_project_type(text: str) -> str | None:
    """
    Normalize project type strings.

    Args:
        text: Raw project type text.

    Returns:
        Normalized type string, or None if unrecognized.
    """
    if not text:
        return None

    text_lower = text.lower().strip()

    # Map common variations to standard types
    type_map = {
        "web": ["web", "website", "web application", "web app"],
        "mobile": ["mobile", "mobile app", "android", "ios", "flutter"],
        "desktop": ["desktop", "desktop app", "windows app"],
        "ml": ["ml", "machine learning", "ai", "artificial intelligence", "deep learning"],
        "data": ["data", "data science", "analytics", "data analysis"],
        "iot": ["iot", "internet of things", "embedded"],
        "blockchain": ["blockchain", "crypto", "web3"],
        "game": ["game", "gaming", "unity", "unreal"],
        "other": ["other", "misc", "miscellaneous"],
    }

    for standard_type, variations in type_map.items():
        if any(var in text_lower for var in variations):
            return standard_type

    return "other"
