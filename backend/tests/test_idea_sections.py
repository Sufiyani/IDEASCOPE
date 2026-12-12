"""Splitting an idea document into the form's fields by its headings (pure code, no AI)."""

from app.ingestion.idea_sections import split_idea_sections


def test_headings_in_many_styles():
    text = """FYP Proposal Idea

1. Introduction
An app that helps farmers find the right fertilizer
for their soil.

2. Problem Statement:
Farmers guess the amount of fertilizer.

Key Features
- Soil photo analysis
- Fertilizer advice in Urdu
• Weather alerts for
  the next three days

## Tech Stack
React Native
Python (FastAPI), PostgreSQL

Supervisor: Sir Example
"""
    s = split_idea_sections(text)
    assert s["idea"] == "An app that helps farmers find the right fertilizer for their soil."
    assert s["problem"] == "Farmers guess the amount of fertilizer."
    # bullets removed; a wrapped line starting in lower case joins the item above
    assert s["features"] == [
        "Soil photo analysis",
        "Fertilizer advice in Urdu",
        "Weather alerts for the next three days",
    ]
    assert s["tools"] == ["React Native", "Python (FastAPI)", "PostgreSQL"]
    assert s["supervisors"] == ["Sir Example"]
    assert "title" not in s  # no title heading: the student's typed title stays


def test_text_before_the_first_heading_is_the_idea_when_there_is_no_idea_heading():
    s = split_idea_sections(
        "A smart cane for blind people.\n\nFeatures\nObstacle alert\n\nTools\nArduino"
    )
    assert s["idea"] == "A smart cane for blind people."
    assert s["features"] == ["Obstacle alert"] and s["tools"] == ["Arduino"]


def test_research_type_and_inline_values():
    s = split_idea_sections("Title: Crop yield study\nProject Type: Research based\nIdea\nX")
    assert s["title"] == "Crop yield study" and s["project_type"] == "research"


def test_no_headings_means_no_split():
    """Free text (or only one heading) is not split: the whole text stays the idea, as before."""
    assert split_idea_sections("Hum ek app banana chahte hain jo daant ki bimari pehchane.") == {}
    assert split_idea_sections("Features\nLogin\nDashboard") == {}
    assert split_idea_sections("") == {}


def test_a_sentence_with_a_colon_is_not_a_heading():
    s = split_idea_sections(
        "Idea\nOur main idea: an app for blood donors.\nThe problem: few donors.\n"
        "Features\nDonor map"
    )
    # 'Our main idea:' is no heading; 'The problem:' is one (a known heading + value)
    assert s["idea"] == "Our main idea: an app for blood donors."
    assert s["problem"] == "few donors."
    assert s["features"] == ["Donor map"]
