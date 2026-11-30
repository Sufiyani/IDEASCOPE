"""Make the tagged SSUET proposal template from the official form (run once, output in Git).

    python -m app.docgen.build_template

Input:  templates/ssuet_proposal_original.docx  (the official "FYP Proposal Form", unchanged)
Output: templates/ssuet_proposal_template.docx  (same file with docxtpl / Jinja tags)

Only fields the group fills are tagged. The template's own instructions in
brackets are replaced by the generated content. Project Number, the committee
comments table and "Other Comments and Suggestions" stay blank, because they are
for the FYP committee. Paragraphs that carry a section break are never deleted
(that would change the page layout), only emptied.

The script finds paragraphs by their text, not by position, and fails loudly
if the form changes, so a new SSUET form version cannot be tagged wrongly.
"""

from __future__ import annotations

import copy
from pathlib import Path

import docx
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from docx.text.paragraph import Paragraph

TEMPLATES = Path(__file__).parent / "templates"
ORIGINAL = TEMPLATES / "ssuet_proposal_original.docx"
TAGGED = TEMPLATES / "ssuet_proposal_template.docx"

# section heading -> (instruction text it starts with, loop variable, item expression)
TEXT_SECTIONS = {
    "Project Background, Scope and Introduction": ("(Write down brief", "background", "{{ x }}"),
    "Similar Projects and Literature Review": ("(Detailed summary", "literature", "{{ x }}"),
    "Problem Statement": ("(What is the problem", "problem", "{{ x }}"),
    "Features": ("(Specify the features", "features", "{{r x }}"),
    "Expected Tools and Technology Requirements": (
        "(You should provide a detailed list",
        "tools",
        "{{r x }}",
    ),
    "Letters/Recommendations": ("(Should you need", "letters", "{{ x }}"),
    "References": ("(List and number", "references", "{{ x }}"),
}


def _find(doc, starts_with: str, after: int = 0) -> int:
    for i, p in enumerate(doc.paragraphs[after:], start=after):
        if p.text.strip().startswith(starts_with):
            return i
    raise ValueError(f"paragraph starting with {starts_with!r} not found: has the form changed?")


def _has_section_break(p: Paragraph) -> bool:
    return p._p.find(".//" + qn("w:sectPr")) is not None


def _set_text(p: Paragraph, value: str) -> None:
    """Replace the paragraph's text with one plain 12 pt run (font of the first run kept).

    The form's instructions are small italics; generated content must look like normal text.
    """
    runs = p.runs
    keep = copy.deepcopy(runs[0]._r) if runs else None
    for r in runs:
        r._r.getparent().remove(r._r)
    if keep is not None:
        for t in keep.findall(qn("w:t")) + keep.findall(qn("w:tab")):
            keep.remove(t)
        r_pr = keep.find(qn("w:rPr"))
        if r_pr is not None:
            for tag in ("w:i", "w:iCs", "w:sz", "w:szCs", "w:color"):
                for el in r_pr.findall(qn(tag)):
                    r_pr.remove(el)
        p._p.append(keep)
        run = p.runs[-1]
        run.text = value
    else:
        run = p.add_run(value)
    run.font.size = Pt(12)
    if not value.startswith("{%"):
        p.style = "Normal"  # the form's "Body Text" style is 10 pt italics (for instructions)


def _insert_after(p: Paragraph, text: str) -> Paragraph:
    """A copy of p (same style and spacing, no section break) with the given text, after p."""
    new = copy.deepcopy(p._p)
    for sect in new.findall(".//" + qn("w:sectPr")):
        sect.getparent().remove(sect)
    p._p.addnext(new)
    para = Paragraph(new, p._parent)
    _set_text(para, text)
    return para


def _loop(p: Paragraph, var: str, item: str) -> Paragraph:
    """Turn p into `{%p for x in var %}` / item / `{%p endfor %}`; return the item paragraph."""
    _set_text(p, f"{{%p for x in {var} %}}")
    body = _insert_after(p, item)
    _insert_after(body, "{%p endfor %}")
    return body


def _tag_text_sections(doc) -> None:
    for heading, (instruction, var, item) in TEXT_SECTIONS.items():
        h = _find(doc, heading)
        i = _find(doc, instruction, after=h)
        _loop(doc.paragraphs[i], var, item)
    # The Features instruction continues after a section break ("are making your project..."):
    # empty it but keep the paragraph, because the next one carries the section break.
    rest = _find(doc, "are making your project distinctive")
    _set_text(doc.paragraphs[rest], "")


def _tag_methodology_and_planning(doc) -> None:
    i = _find(
        doc, "(Please describe the technical details", after=_find(doc, "Design and Development")
    )
    p = doc.paragraphs[i]
    _set_text(p, "{%p for x in methodology %}")
    body = _insert_after(p, "{{ x }}")
    end = _insert_after(body, "{%p endfor %}")
    start_d = _insert_after(end, "{%p for d in diagrams %}")
    image = _insert_after(start_d, "{{ d.image }}")
    image.alignment = 1  # centre
    caption = _insert_after(image, "{{ d.caption }}")
    caption.alignment = 1
    _insert_after(caption, "{%p endfor %}")

    i = _find(doc, "(You should provide a detailed schedule", after=_find(doc, "Project Planning"))
    p = doc.paragraphs[i]
    _set_text(p, "{{ planning_intro }}")
    gantt = _insert_after(p, "{{ gantt }}")
    gantt.alignment = 1
    caption = _insert_after(gantt, "{{ gantt_caption }}")
    caption.alignment = 1
    _schedule_table(doc, caption)


def _schedule_table(doc, after: Paragraph) -> None:
    """Task / weeks / responsible table with a docxtpl row loop, placed after `after`."""
    table = doc.add_table(rows=4, cols=4)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    table._tbl.tblPr.append(borders)
    indent = OxmlElement("w:tblInd")  # line up with the section text
    indent.set(qn("w:w"), "830")
    indent.set(qn("w:type"), "dxa")
    borders.addprevious(indent)  # schema order: tblInd comes before tblBorders
    rows = [
        ["#", "Task", "Weeks", "Responsible"],
        ["{%tr for t in schedule %}", "", "", ""],
        ["{{ t.no }}", "{{ t.name }}", "{{ t.weeks }}", "{{ t.owners }}"],
        ["{%tr endfor %}", "", "", ""],
    ]
    for row, values in zip(table.rows, rows, strict=True):
        for i, (cell, value) in enumerate(zip(row.cells, values, strict=True)):
            cell.width = (Mm(10), Mm(80), Mm(22), Mm(40))[i]
            run = cell.paragraphs[0].add_run(value)
            run.font.size = Pt(10)
            run.bold = row is table.rows[0]
    table.autofit = False
    for i, width in enumerate((Mm(10), Mm(80), Mm(22), Mm(40))):
        table.columns[i].width = width  # grid widths: LibreOffice ignores cell widths alone
    after._p.addnext(table._tbl)


def _tag_credentials(doc) -> None:
    title = doc.paragraphs[_find(doc, "Project Title")]
    runs = title.runs
    # the blank line after "Title:" is an underlined tab; the title goes in its place
    for r in runs[3:]:
        r._r.getparent().remove(r._r)
    title.add_run("{{ title }}").font.size = runs[0].font.size

    for label, var in (
        ("Research Based Project", "status_research"),
        ("Product Based / Service Based Project", "status_product"),
    ):
        p = doc.paragraphs[_find(doc, label)]
        box = p.runs[0]._r  # the empty rectangle drawn in front of the label
        box.getparent().remove(box)
        p.paragraph_format.left_indent = Pt(72)
        mark = copy.deepcopy(p.runs[0]._r)  # same font as the label
        p.runs[0]._r.addprevious(mark)
        p.runs[0].text = f"{{{{ {var} }}}}  "
        p.runs[0].font.name = "Segoe UI Symbol"

    members, categories, sdgs, _committee = doc.tables
    for row_no, row in enumerate(members.rows[1:]):
        values = [
            f"{{{{ members[{row_no}].no }}}}",
            f"{{{{ members[{row_no}].name }}}}",
            f"{{{{ members[{row_no}].roll_no }}}}",
            f"{{{{ members[{row_no}].email }}}}",
        ]
        for cell, value in zip(row.cells, values, strict=True):
            cell.paragraphs[0].text = value
            cell.paragraphs[0].runs[0].font.size = Pt(10)

    for table, var in ((categories, "cat"), (sdgs, "sdg")):
        for row in table.rows[1:]:
            for name_cell, tick_cell in (
                (row.cells[0], row.cells[1]),
                (row.cells[2], row.cells[3]),
            ):
                name = " ".join(name_cell.text.split())
                if not name:
                    continue
                tick_cell.paragraphs[0].text = f"{{{{ {var}[{name!r}] }}}}"
                tick_cell.paragraphs[0].alignment = 1


def _tag_appendices(doc) -> None:
    i = _find(doc, "Expected FYP Supervisors")
    lines = [p for p in doc.paragraphs[i + 1 : i + 6] if p.text and not p.text.strip()]
    if len(lines) != 3:
        raise ValueError("expected three blank supervisor lines: has the form changed?")
    for n, p in enumerate(lines):
        p.text = f"{{{{ supervisors[{n}] }}}}"


def _keep_headings_with_tables(doc) -> None:
    """A label right before a table ("f. Project related to SDGs") must not end a page alone."""
    for label in ("Group Members", "Project Category", "Project related to SDGs"):
        i = _find(doc, label)
        for p in doc.paragraphs[i : i + 4]:  # the label and the empty lines up to the table
            p.paragraph_format.keep_with_next = True


def _continuous_sections(doc) -> None:
    """Let the generated text flow from page to page.

    The form has fixed page breaks for students who type into it (one falls in the
    middle of Features); with generated text of any length they leave half-empty
    pages. Only the last section (FYP committee comments) keeps its own page.
    """
    for section in doc.sections[1:-1]:
        section.start_type = WD_SECTION.CONTINUOUS


def build(original: Path = ORIGINAL, tagged: Path = TAGGED) -> Path:
    doc = docx.Document(str(original))
    _tag_credentials(doc)
    _tag_text_sections(doc)
    _tag_methodology_and_planning(doc)
    _tag_appendices(doc)
    _continuous_sections(doc)
    _keep_headings_with_tables(doc)
    for p in doc.paragraphs:  # nothing may contain a leftover instruction
        if (
            p.text.strip().startswith("(")
            and "For FYP" not in p.text
            and "Write down the name" not in p.text
        ):
            raise ValueError(f"untagged instruction left: {p.text[:60]!r}")
    if any(_has_section_break(p) and p.text.startswith("{%") for p in doc.paragraphs):
        raise ValueError("a loop tag landed on a section-break paragraph")
    doc.save(str(tagged))
    return tagged


if __name__ == "__main__":
    print(build())
