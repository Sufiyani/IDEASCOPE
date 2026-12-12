"""Split an uploaded idea document into the idea form's fields, by its headings.

Pure code, no AI: a line that is only a known heading ("Problem it solves", "Main
features", "Tools and technology", ...) starts a section, and the lines under it go into
that field. "Project type: Product / Service" (heading and value on one line) works too.

When the document has fewer than two known headings, nothing is split and the whole text
stays the idea text, as before. The AI still reads everything: the idea text and every
form field go into the Idea Profile.
"""

from __future__ import annotations

import re

# heading text (lower case, without punctuation) -> form field
HEADINGS: dict[str, str] = {}
for _field, _names in {
    "title": ["project title", "title", "project name", "title of the project"],
    "project_type": ["project type", "type of project", "type"],
    "idea": [
        "your idea",
        "idea",
        "project idea",
        "the idea",
        "idea description",
        "description",
        "project description",
        "overview",
        "project overview",
        "introduction",
        "abstract",
        "summary",
    ],
    "problem": [
        "problem it solves",
        "problem",
        "problems",
        "problem statement",
        "the problem",
        "problem solved",
        "problems solved",
        "problem it will solve",
    ],
    "users": [
        "target users",
        "target user",
        "users",
        "target audience",
        "intended users",
        "end users",
        "beneficiaries",
        "who will use it",
        "stakeholders",
    ],
    "features": [
        "main features",
        "features",
        "key features",
        "core features",
        "project features",
        "proposed features",
        "functionalities",
        "functionality",
        "modules",
        "feature list",
    ],
    "tools": [
        "tools and technology",
        "tools and technologies",
        "tools & technology",
        "tools & technologies",
        "technology",
        "technologies",
        "tech stack",
        "technology stack",
        "tools",
        "tools used",
        "technologies used",
        "tools and techniques",
    ],
    "supervisors": ["supervisor", "supervisors", "proposed supervisor", "supervised by"],
}.items():
    for _name in _names:
        HEADINGS[_name] = _field

LIST_FIELDS = {"features", "tools", "supervisors"}
_BULLET = re.compile(r"^\s*(?:[-*•▪◦·]+|\(?\d{1,2}[.)]|\(?[a-zA-Z][.)])\s+")
_NUMBERED_HEADING = re.compile(r"^\s*(?:\d{1,2}(?:\.\d{1,2})*[.)]?|#{1,6})\s*")


def _heading_key(text: str) -> str:
    """'2. Main Features:' -> 'main features'."""
    text = _NUMBERED_HEADING.sub("", text.strip())
    text = re.sub(r"[*_#:\-–—]+", " ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def _heading(line: str) -> tuple[str, str] | None:
    """(field, value on the same line) when the line is a known heading, else None."""
    if not line.strip() or len(line) > 120:
        return None
    key = _heading_key(line)
    if key in HEADINGS:
        return HEADINGS[key], ""
    if ":" in line:  # "Project type: Product / Service"
        head, value = line.split(":", 1)
        key = _heading_key(head)
        if key in HEADINGS and len(key.split()) <= 5:
            return HEADINGS[key], value.strip()
    return None


def _prose(lines: list[str]) -> str:
    """Join wrapped lines into paragraphs (a blank line starts a new paragraph)."""
    paragraphs, current = [], []
    for line in lines:
        if line.strip():
            current.append(line.strip())
        elif current:
            paragraphs.append(" ".join(current))
            current = []
    if current:
        paragraphs.append(" ".join(current))
    return "\n\n".join(paragraphs)


def _items(lines: list[str], split_commas: bool) -> list[str]:
    """One item per line, bullets removed; a line starting in lower case continues the
    previous item (a long item that the PDF wrapped)."""
    items: list[str] = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        bulleted = bool(_BULLET.match(line))
        line = _BULLET.sub("", line).strip()
        if not line:
            continue
        if items and not bulleted and line[0].islower():
            items[-1] = f"{items[-1]} {line}"
        else:
            items.append(line)
    if split_commas:
        items = [part.strip() for item in items for part in item.split(",") if part.strip()]
    return items


def _project_type(value: str) -> str | None:
    value = value.lower()
    if "research" in value:
        return "research"
    if "product" in value or "service" in value:
        return "product_service"
    return None


def split_idea_sections(text: str) -> dict:
    """The fields found in the document, e.g. {"title": ..., "problem": ..., "features": [...]}.

    Empty when the document has fewer than two known headings (then it is not split)."""
    sections: dict[str, list[str]] = {}
    preamble: list[str] = []
    current: str | None = None
    for line in (text or "").splitlines():
        found = _heading(line)
        if found:
            current, value = found
            sections.setdefault(current, [])
            if value:
                sections[current].append(value)
        elif current is None:
            preamble.append(line)
        else:
            sections[current].append(line)

    if len(sections) < 2:
        return {}

    fields: dict = {}
    for field, lines in sections.items():
        if field == "title":
            title = " ".join(line.strip() for line in lines if line.strip())
            if title:
                fields["title"] = title[:255]
        elif field == "project_type":
            kind = _project_type(" ".join(lines))
            if kind:
                fields["project_type"] = kind
        elif field in LIST_FIELDS:
            items = _items(lines, split_commas=field != "features")
            if items:
                fields[field] = items
        elif field == "users":
            users = ", ".join(_items(lines, split_commas=False))
            if users:
                fields["users"] = users
        else:  # idea, problem
            prose = _prose(lines)
            if prose:
                fields[field] = prose

    if "idea" not in fields:
        intro = _prose(preamble)
        if intro:
            fields["idea"] = intro
    return fields
