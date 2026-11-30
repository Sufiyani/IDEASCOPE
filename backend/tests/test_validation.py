"""Tests of the strict JSON schema sent to Claude's structured outputs."""

from __future__ import annotations

from pydantic import BaseModel

from app.ai.suggestions import SuggestionList
from app.ai.validation import strict_schema


class Inner(BaseModel):
    title: str  # a field named like a schema keyword
    default: int = 3


class Outer(BaseModel):
    items: list[Inner]


def test_fields_named_like_keywords_are_kept_and_required():
    item = strict_schema(Outer)["properties"]["items"]["items"]
    assert set(item["properties"]) == {"title", "default"}
    assert item["required"] == ["title", "default"]
    assert item["additionalProperties"] is False
    assert "title" not in item["properties"]["title"]  # the keyword itself is removed
    assert "default" not in item["properties"]["default"]


def test_no_refs_left_and_suggestion_title_required():
    schema = strict_schema(SuggestionList)
    assert "$ref" not in str(schema) and "$defs" not in schema
    suggestion = schema["properties"]["suggestions"]["items"]
    assert "title" in suggestion["required"]
