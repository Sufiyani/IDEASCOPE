"""The student's own reference list, taken from an uploaded report by code (no LLM).

A report usually ends with a "References" (or "Bibliography") heading followed by
numbered entries ("[1] ...", "1. ...") that a PDF often wraps over two lines.
This module finds the last such heading, joins wrapped lines into one entry per
reference and returns the entries without their numbers. Every entry is copied
from the student's own text, so the proposal never shows a reference that the
student did not write (the 'no invented content' rule still holds).

Nothing is returned when the report has no reference list; the proposal then
cites only the compared past projects, as before.
"""

from __future__ import annotations

import re
from collections import Counter

MAX_REFERENCES = 40
MAX_ENTRY_CHARS = 500
MIN_ENTRY_CHARS = 15

HEADING = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s+)?(?:references|bibliography|works\s+cited|reference\s+list)"
    r"\s*:?\s*$",
    re.IGNORECASE,
)
STOP = re.compile(
    r"^\s*(?:\d+(?:\.\d+)*\.?\s+)?(?:appendix|appendices|annex|expected\s+fyp\s+supervisors"
    r"|fyp\s+committee|glossary|acknowledg)",
    re.IGNORECASE,
)
BRACKET = re.compile(r"^\s*\[(\d{1,3})\]\s*(.*)$")
DOTTED = re.compile(r"^\s*(\d{1,3})[.)]\s+(.*)$")
AUTHOR_START = re.compile(r"^[A-Z][A-Za-z'’\-]+,\s+(?:[A-Z]\.|[A-Z][a-z]+)")  # APA: "Lewis, P."
PAGE_LINE = re.compile(r"^(?:page\s*)?\d{1,4}(?:\s*(?:of|/)\s*\d{1,4})?$", re.IGNORECASE)
SHORT_HEADING = re.compile(r"^\d{1,2}(?:\.\d+)*\.?\s+[A-Z][A-Za-z&/,\- ]{2,60}$")


def _clean(entry: str) -> str:
    return " ".join(entry.split()).strip()


def extract_references(text: str) -> list[str]:
    """The entries of the report's last reference list, in order, without numbers."""
    lines = [line.strip() for line in (text or "").splitlines()]
    start = None
    for i, line in enumerate(lines):
        if HEADING.match(line):
            start = i + 1  # the last heading wins: the table of contents comes first
    if start is None:
        return []

    # page headers and footers repeat on every page: skip lines seen three times or more
    repeated = {line for line, n in Counter(x for x in lines if x).items() if n >= 3}

    entries: list[str] = []
    style = None  # "bracket", "dotted" or "plain", decided by the first entry
    for line in lines[start:]:
        if not line or line in repeated or PAGE_LINE.match(line):
            continue
        if STOP.match(line):
            break
        bracket, dotted = BRACKET.match(line), DOTTED.match(line)
        if style is None:
            style = "bracket" if bracket else "dotted" if dotted else "plain"
        if style == "bracket" and not bracket and SHORT_HEADING.match(line):
            break  # the next numbered chapter after a "[n]" list
        if style == "bracket" and bracket:
            entries.append(bracket.group(2))
        elif style == "dotted" and dotted:
            entries.append(dotted.group(2))
        elif style == "plain" and (not entries or AUTHOR_START.match(line)):
            entries.append(line)
        elif entries:
            entries[-1] += " " + line  # a wrapped line of the same entry
        if len(entries) > MAX_REFERENCES:
            break

    out: list[str] = []
    for entry in entries[:MAX_REFERENCES]:
        entry = _clean(entry)
        if MIN_ENTRY_CHARS <= len(entry) <= MAX_ENTRY_CHARS and entry not in out:
            out.append(entry)
    return out


def without_past_projects(references: list[str], past_titles: list[str]) -> list[str]:
    """Drop entries that name a compared past project: those are already listed by code."""
    titles = [t.lower() for t in past_titles if len(t) >= 4]
    return [r for r in references if not any(t in r.lower() for t in titles)]
