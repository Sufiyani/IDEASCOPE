"""Fill the SSUET proposal form (docxtpl) from a ProposalDocument (pure code, no LLM).

ProposalDocument holds everything the form needs, already written: the AI
writer (app.ai.proposal_writer) produces the text, app.docgen.gantt the chart,
app.docgen.diagrams the diagram images. This module only places them in the
tagged template (templates/ssuet_proposal_template.docx, made by build_template).

Ticks: only the primary category is ticked (the quota counts the primary
category only); every SDG of the Final Scope is ticked.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from docx.shared import Mm
from docxtpl import DocxTemplate, InlineImage, RichText
from PIL import Image

from app.docgen.gantt import Task

TEMPLATE = Path(__file__).parent / "templates" / "ssuet_proposal_template.docx"
MAX_MEMBERS = 4
TICK = "√"
CHECKED, UNCHECKED = "☑", "☐"

# SDG names exactly as printed on the SSUET form
SDG_NAMES = {
    1: "No Poverty",
    2: "Zero Hunger",
    3: "Good Health and Well-Being",
    4: "Quality Education",
    5: "Gender Equality",
    6: "Clean Water and Sanitation",
    7: "Affordable and Clean Energy",
    8: "Decent Work and Economic Growth",
    9: "Industry, Innovation and Infrastructure",
    10: "Reduce Inequalities",
    11: "Sustainable Cities and Communities",
    12: "Responsible Consumption and Production",
    13: "Climate Action",
    14: "Life Below Water",
    15: "Life On Land",
    16: "Peace, Justice and Strong Institutions",
    17: "Partnerships for the Goals",
}
CATEGORY_NAMES = [
    "Artificial Intelligence and Big Data",
    "Augmented and Virtual Reality",
    "E-Health",
    "E-Commerce",
    "Internet of Things (IoT)",
    "Block Chain",
    "Cloud Computing and Cyber Security",
    "Game Development",
    "Graphics Animation",
    "Nano Technology",
    "Shared Economy",
    "Other",
]


@dataclass
class Member:
    name: str
    roll_no: str
    email: str = ""


@dataclass
class Feature:
    title: str
    description: str
    distinctive: bool = False  # no compared past project offers it


@dataclass
class Tool:
    kind: str  # "Software" or "Hardware"
    name: str
    purpose: str
    how_to_get: str = ""  # for items the university may not have


@dataclass
class Diagram:
    image: Path
    caption: str


@dataclass
class ProposalDocument:
    title: str
    members: list[Member]
    project_type: str  # "research" | "product_service" | "both"
    primary_category: str
    sdgs: list[int]
    background: list[str]
    literature: list[str]
    problem: list[str]
    features: list[Feature]
    tools: list[Tool]
    methodology: list[str]
    diagrams: list[Diagram]
    planning_intro: str
    gantt: Path
    schedule: list[Task]
    references: list[str]
    letters: list[str] = field(default_factory=lambda: ["None required."])
    supervisors: list[str] = field(default_factory=list)


MAX_WIDTH_MM, MAX_HEIGHT_MM = 150, 170


def _image(tpl: DocxTemplate, path: Path, max_width_mm: float = MAX_WIDTH_MM) -> InlineImage:
    """Natural size (96 dpi), shrunk to fit the page width and height; never enlarged."""
    with Image.open(path) as im:
        width_px, height_px = im.size
        dpi = (im.info.get("dpi") or (96, 96))[0] or 96
    width = width_px / dpi * 25.4
    height = height_px / dpi * 25.4
    scale = min(1.0, max_width_mm / width, MAX_HEIGHT_MM / height)
    return InlineImage(tpl, str(path), width=Mm(width * scale))


def _feature_text(n: int, f: Feature) -> RichText:
    rt = RichText()
    rt.add(f"{n}. ")
    rt.add(f.title, bold=True)
    if f.description:
        rt.add(f": {f.description}")
    if f.distinctive:
        rt.add(" (Distinctive: none of the compared past projects offers this.)", italic=True)
    return rt


def _tool_text(t: Tool) -> RichText:
    rt = RichText()
    rt.add(f"{t.kind}: ", italic=True)
    rt.add(t.name, bold=True)
    rt.add(f": {t.purpose.rstrip('.')}.")
    if t.how_to_get:
        rt.add(f" {t.how_to_get}")
    return rt


def _schedule_rows(tasks: list[Task]) -> list[dict]:
    return [
        {
            "no": str(n),
            "name": t.name,
            "weeks": str(t.start_week) if t.weeks == 1 else f"{t.start_week}–{t.end_week}",
            "owners": ", ".join(t.owners) or "All members",
        }
        for n, t in enumerate(tasks, start=1)
    ]


def build_context(tpl: DocxTemplate, doc: ProposalDocument) -> dict:
    if not doc.members:
        raise ValueError("a proposal needs at least one group member")
    if len(doc.members) > MAX_MEMBERS:
        raise ValueError(f"the SSUET form has room for {MAX_MEMBERS} members")
    members = [
        {"no": str(i), "name": m.name, "roll_no": m.roll_no, "email": m.email}
        for i, m in enumerate(doc.members, start=1)
    ]
    members += [{"no": "", "name": "", "roll_no": "", "email": ""}] * (MAX_MEMBERS - len(members))
    if doc.primary_category not in CATEGORY_NAMES:
        raise ValueError(f"unknown category {doc.primary_category!r}")
    unknown = [n for n in doc.sdgs if n not in SDG_NAMES]
    if unknown:
        raise ValueError(f"unknown SDG number(s) {unknown}")

    research = doc.project_type in ("research", "both")
    product = doc.project_type in ("product_service", "both")
    return {
        "title": doc.title,
        "members": members,
        "status_research": CHECKED if research else UNCHECKED,
        "status_product": CHECKED if product else UNCHECKED,
        "cat": {name: TICK if name == doc.primary_category else "" for name in CATEGORY_NAMES},
        "sdg": {name: TICK if n in doc.sdgs else "" for n, name in SDG_NAMES.items()},
        "background": doc.background,
        "literature": doc.literature,
        "problem": doc.problem,
        "features": [_feature_text(i, f) for i, f in enumerate(doc.features, start=1)],
        "tools": [_tool_text(t) for t in doc.tools],
        "methodology": doc.methodology,
        "diagrams": [
            {
                "image": _image(tpl, d.image),
                "caption": f"Figure {i}: {d.caption}",
            }
            for i, d in enumerate(doc.diagrams, start=1)
        ],
        "planning_intro": doc.planning_intro,
        "gantt": _image(tpl, doc.gantt, max_width_mm=160),
        "gantt_caption": f"Figure {len(doc.diagrams) + 1}: Gantt chart of the project plan",
        "schedule": _schedule_rows(doc.schedule),
        "letters": doc.letters or ["None required."],
        "references": [f"[{i}] {r}" for i, r in enumerate(doc.references, start=1)],
        "supervisors": (doc.supervisors + ["", "", ""])[:3],
    }


def render_docx(doc: ProposalDocument, out: Path, template: Path = TEMPLATE) -> Path:
    """Fill the SSUET form and save it as a .docx file."""
    tpl = DocxTemplate(str(template))
    tpl.render(build_context(tpl, doc), autoescape=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    tpl.save(str(out))
    return out
