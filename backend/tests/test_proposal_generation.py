"""Proposal generation without a database: writer checks, diagrams safety, Word output."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import docx
import pytest

from app.ai import diagrams
from app.ai.extraction import IdeaProfile
from app.ai.proposal_writer import (
    FeatureText,
    PlanTask,
    ProjectPlan,
    ProposalInput,
    ProposalSections,
    ScopeFeature,
    SimilarProjectRef,
    build_plan_message,
    build_sections_message,
    check_written,
    clean_citations,
    clean_plan,
    merge_features,
    write_proposal,
)
from app.ai.providers.mock_provider import MockProvider
from app.docgen.build_template import TAGGED, build
from app.docgen.gantt import DEFAULT_MILESTONES, Milestone, Task, draw_gantt
from app.docgen.proposal_doc import Diagram, Member, ProposalDocument, render_docx

JAR = os.getenv("PLANTUML_JAR", diagrams.PLANTUML_JAR)
needs_plantuml = pytest.mark.skipif(
    not (Path(JAR).is_file() and shutil.which("java")), reason="PlantUML/Java not installed"
)


def proposal_input(similar=True) -> ProposalInput:
    return ProposalInput(
        title="SmileCheck",
        project_type="product_service",
        profile=IdeaProfile.example(),
        features=[
            ScopeFeature("X-ray dental disease detection", "Finds caries."),
            ScopeFeature("Urdu voice explanation", "Reads the result in Urdu.", True),
        ],
        objectives=["Detect dental diseases from X-rays"],
        members=["Ali Khan", "Sara Ahmed"],
        primary_category="E-Health",
        sdgs=[3],
        form={"platform": "mobile"},
        similar=[SimilarProjectRef("ToothScan AI", "2022F", "Detects caries.", ["X-ray"])]
        if similar
        else [],
    )


# ── writer checks ────────────────────────────────────────────────────────────


def test_citations_without_a_reference_are_removed():
    text, removed = clean_citations(["As shown in [1] and [3], and [2]."], 2)
    assert text == ["As shown in [1] and, and [2]."]
    assert removed == [3]
    assert clean_citations(["Earlier work [1]."], 0) == (["Earlier work."], [1])


def test_feature_titles_come_from_the_final_scope():
    scope = [ScopeFeature("Disease detection", "own"), ScopeFeature("Urdu voice", "own", True)]
    written = [FeatureText(title="disease  DETECTION", description="LLM text")]
    merged = merge_features(scope, written)
    assert [f.title for f in merged] == ["Disease detection", "Urdu voice"]
    assert merged[0].description == "LLM text"
    assert merged[1].description == "own" and merged[1].distinctive
    # same count but reworded titles: matched by position
    reworded = [
        FeatureText(title="Detection", description="a"),
        FeatureText(title="V", description="b"),
    ]
    assert [f.description for f in merge_features(scope, reworded)] == ["a", "b"]


def test_plan_is_clamped_and_keeps_only_real_members():
    plan = ProjectPlan(
        planning_intro="x",
        tasks=[
            PlanTask(name="Late", phase="Closing", start_week=40, weeks=9, owners=["Ghost"]),
            PlanTask(name="Start", phase="Planning", start_week=0, weeks=0, owners=["ali khan"]),
        ],
    )
    tasks = clean_plan(plan, ["Ali Khan", "Sara"], [Milestone("Final Defense", 34)])
    assert [t.name for t in tasks] == ["Start", "Late"]
    assert (tasks[0].start_week, tasks[0].weeks, tasks[0].owners) == (1, 1, ["Ali Khan"])
    assert tasks[1].end_week <= 33 and tasks[1].owners == ["All members"]


def test_sections_message_lists_features_and_references():
    message = build_sections_message(proposal_input())
    assert "2. Urdu voice explanation [distinctive]" in message
    assert "[1] ToothScan AI (Batch 2022F)" in message
    assert "already has: X-ray" in message
    assert "no closely related past project" in build_sections_message(proposal_input(False))


def test_write_proposal_with_the_mock_provider():
    written, usage = write_proposal(proposal_input(), MockProvider())
    assert [u.task for u in usage] == ["proposal_sections", "project_plan"]
    assert written.references == [
        (
            '"ToothScan AI," Final Year Project, Department of Software Engineering, '
            "Sir Syed University of Engineering & Technology, Karachi, Batch 2022F."
        )
    ]
    assert [f.title for f in written.features][1] == "Urdu voice explanation"
    assert written.features[1].distinctive
    assert check_written(written) == []
    # no references: the mock's [1] in the literature review is removed
    written, _ = write_proposal(proposal_input(similar=False), MockProvider())
    assert not any("[1]" in p for p in written.literature)
    assert written.notes and "literature" in written.notes[0]


def test_student_references_follow_the_past_projects():
    data = proposal_input()
    data.student_references = ["Lewis, P. et al. Retrieval-Augmented Generation. 2020."]
    message = build_sections_message(data)
    assert "[1] ToothScan AI (Batch 2022F)" in message
    assert "own references, from their report (cite as [n]):\n[2] Lewis, P." in message
    written, _ = write_proposal(data, MockProvider())
    assert len(written.references) == 2
    assert written.references[1] == "Lewis, P. et al. Retrieval-Augmented Generation. 2020."
    # [2] is a real reference now, so it is kept; [3] is still removed
    text, removed = clean_citations(["RAG [2] and more [3]."], len(data.references))
    assert text == ["RAG [2] and more."] and removed == [3]


def test_team_size_and_project_length_never_reach_the_writer():
    data = proposal_input()
    data.profile = IdeaProfile.example().model_copy(
        update={
            "constraints": [
                "Team of three members",
                "Proposed 30-week development timeline",
                "Must finish within two semesters",
                "Group has 2 students",
                "Only free API tiers can be used",
                "Answers within about 15 seconds",
            ]
        }
    )
    assert data.constraints == [
        "Only free API tiers can be used",
        "Answers within about 15 seconds",
    ]
    message = build_sections_message(data)
    assert "three members" not in message and "30-week" not in message
    assert "Only free API tiers can be used" in message
    plan_message = build_plan_message(data, ProposalSections.example())
    assert "three members" not in plan_message and "30-week" not in plan_message


# ── diagrams ─────────────────────────────────────────────────────────────────


def test_sanitize_removes_file_and_url_access():
    code = diagrams.sanitize(
        "@startuml\n!include /code/.env\n  !includeurl http://x\n%load_json('a')\n"
        "actor A\nnote: see https://evil\n!theme cerulean\n@enduml"
    )
    assert code == "@startuml\n!pragma layout smetana\nactor A\n@enduml\n"


def test_missing_plantuml_leaves_diagrams_out(tmp_path):
    rendered, usage, notes = diagrams.make_diagrams(
        "T", ["F"], ["M"], tmp_path, MockProvider(), jar=str(tmp_path / "none.jar")
    )
    assert rendered == [] and len(usage) == 1  # no paid fix call for a missing tool
    assert len(notes) == 3 and "not found" in notes[0]


@needs_plantuml
def test_mock_diagrams_render(tmp_path):
    rendered, _, notes = diagrams.make_diagrams("T", ["F"], ["M"], tmp_path, MockProvider(), JAR)
    assert notes == []
    assert [d.kind for d in rendered] == ["use_case", "architecture", "activity"]
    assert all(d.image.read_bytes().startswith(b"\x89PNG") for d in rendered)


@needs_plantuml
def test_sandbox_blocks_include_even_without_sanitize(tmp_path):
    with pytest.raises(diagrams.RenderError):
        diagrams.render("@startuml\n!include /etc/passwd\n@enduml\n", tmp_path / "x.png", JAR)


@needs_plantuml
def test_broken_diagram_goes_back_for_a_fix(tmp_path):
    class BrokenFirst(MockProvider):
        def complete_json(self, task, system, user, output_model, effort="medium"):
            answer, usage = super().complete_json(task, system, user, output_model, effort)
            if task == "proposal_diagrams":
                answer.diagrams[0].code = "@startuml\nactor A\nA -> -> (x\n@enduml"
            if task == "proposal_diagram_fix":
                assert "Error" in user and "A -> -> (x" in user
            return answer, usage

    rendered, usage, notes = diagrams.make_diagrams("T", ["F"], ["M"], tmp_path, BrokenFirst(), JAR)
    assert len(rendered) == 3 and notes == []
    assert [u.task for u in usage] == ["proposal_diagrams", "proposal_diagram_fix"]


# ── Word document ────────────────────────────────────────────────────────────


def test_tagged_template_is_up_to_date(tmp_path):
    """The committed template must be what build_template makes from the original form."""
    fresh = build(tagged=tmp_path / "t.docx")
    texts = lambda path: [p.text for p in docx.Document(str(path)).paragraphs]
    assert texts(fresh) == texts(TAGGED)


def _document(tmp_path) -> ProposalDocument:
    tasks = [Task("Requirements", 1, 3, ["Ali Khan"], "Planning"), Task("Build", 4, 8, [], "Dev")]
    gantt = draw_gantt(tasks, DEFAULT_MILESTONES, tmp_path / "gantt.png")
    written, _ = write_proposal(proposal_input(), MockProvider())
    return ProposalDocument(
        title="SmileCheck <AI> & Co",
        members=[Member("Ali Khan", "2023F-BSE-001", "ali@ssuet.edu.pk"), Member("Sara", "002")],
        project_type="product_service",
        primary_category="E-Health",
        sdgs=[3, 9],
        background=written.background,
        literature=written.literature,
        problem=written.problem,
        features=written.features,
        tools=written.tools,
        methodology=written.methodology,
        diagrams=[Diagram(gantt, "Architecture")],
        planning_intro=written.planning_intro,
        gantt=gantt,
        schedule=tasks,
        references=written.references,
        supervisors=["Sir Hasan Zaki"],
    )


def test_render_fills_the_ssuet_form(tmp_path):
    out = render_docx(_document(tmp_path), tmp_path / "p.docx")
    d = docx.Document(str(out))
    body = "\n".join(p.text for p in d.paragraphs)
    assert "{{" not in body and "{%" not in body
    assert "Project Title: SmileCheck <AI> & Co" in body  # escaped correctly, not broken XML
    assert "☐  Research Based Project" in body and "☑  Product Based" in body
    assert "1. X-ray dental disease detection:" in body
    assert "(Distinctive: none of the compared past projects offers this.)" in body
    assert '[1] "ToothScan AI,"' in body and "Figure 1: Architecture" in body
    assert "Figure 2: Gantt chart of the project plan" in body
    assert "(Write down brief" not in body  # the form's instructions are replaced
    members, categories, sdgs, schedule, committee = d.tables
    assert [c.text for c in members.rows[1].cells] == [
        "1", "Ali Khan", "2023F-BSE-001", "ali@ssuet.edu.pk"
    ]  # fmt: skip
    assert [c.text for c in members.rows[3].cells] == ["", "", "", ""]
    ticked = [
        r.cells[i].text for r in categories.rows[1:] for i in (0, 2) if r.cells[i + 1].text == "√"
    ]
    assert ticked == ["E-Health"]
    sdg_ticked = {
        r.cells[i].text for r in sdgs.rows[1:] for i in (0, 2) if r.cells[i + 1].text == "√"
    }
    assert sdg_ticked == {"Good Health and Well-Being", "Industry, Innovation and Infrastructure"}
    assert [c.text for c in schedule.rows[2].cells] == ["2", "Build", "4–11", "All members"]
    assert all(c.text in ("", "√ or X") for r in committee.rows for c in r.cells[1:2])
    assert len(re.findall(r"graphicData", d.element.xml)) >= 3  # logos + images


def test_render_rejects_bad_input(tmp_path):
    doc = _document(tmp_path)
    doc.members = [Member(str(i), str(i)) for i in range(5)]
    with pytest.raises(ValueError, match="4 members"):
        render_docx(doc, tmp_path / "x.docx")
    doc = _document(tmp_path)
    doc.sdgs = [18]
    with pytest.raises(ValueError, match="SDG"):
        render_docx(doc, tmp_path / "x.docx")
