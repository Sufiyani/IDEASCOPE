"""Generate complete proposals for test ideas with the configured LLM (quality check of Feature 4/5).

Uses the Idea Profiles and comparisons cached by run_test_ideas (run that first),
then writes the proposal sections and plan, the diagrams, the Gantt chart, the
SSUET Word file and the suggested defense questions. Everything is saved outside
the repo in ~/.cache/ideascope/generated/<idea id>/ (written.json, questions.json,
the .docx and the images). Each run calls the LLM again (about $0.3 per idea).

Run from backend/ (PlantUML needed for diagrams: set PLANTUML_JAR):
    python -m app.ai.evaluation.run_generation \\
        --data ../../FYP_DATA_FOR_PROJECT/cleaned/projects_2022F.json \\
        --extractions ~/.cache/ideascope/extractions_2022F.json --ids G02 T03
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict
from pathlib import Path

from app.ai.classification import suggest_category_sdgs
from app.ai.defense import DefenseInput, suggest_defense_questions
from app.ai.diagrams import make_diagrams
from app.ai.embeddings import get_embedder
from app.ai.evaluation.run_ai_tests import cached_vectors, enriched_text
from app.ai.evaluation.run_comparison import load_comparison
from app.ai.evaluation.run_test_ideas import (
    COMPARISON_CACHE,
    COMPARISON_VERSION,
    MAX_COMPARED,
    PROFILE_CACHE,
    TEST_FILE,
    TOP_K,
    idea_key,
    load_json,
)
from app.ai.extraction import IdeaProfile, idea_search_text
from app.ai.pipelines import NO_SIMILAR_COSINE
from app.ai.proposal_writer import (
    ProposalInput,
    ScopeFeature,
    SimilarProjectRef,
    check_written,
    write_proposal,
)
from app.ai.providers.factory import get_provider
from app.ai.search import InMemoryIndex
from app.docgen.gantt import DEFAULT_MILESTONES, draw_gantt
from app.docgen.proposal_doc import Diagram, Member, ProposalDocument, render_docx

OUT = Path.home() / ".cache" / "ideascope" / "generated"
MEMBERS = [
    Member("Ayesha Khan", "2023F-BSE-101"),
    Member("Bilal Ahmed", "2023F-BSE-102"),
    Member("Hira Siddiqui", "2023F-BSE-103"),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=os.getenv("IDEASCOPE_DATA"), required=False)
    parser.add_argument("--extractions", required=True)
    parser.add_argument("--ids", nargs="+", required=True)
    args = parser.parse_args()

    projects = {p["id"]: p for p in json.loads(Path(args.data).read_text())["projects"]}
    extractions = json.loads(Path(args.extractions).expanduser().read_text())
    ideas = [i for i in json.loads(TEST_FILE.read_text())["ideas"] if i["id"] in args.ids]
    profiles, comparisons = load_json(PROFILE_CACHE), load_json(COMPARISON_CACHE)
    texts = [enriched_text(p, extractions[p["id"]]) for p in projects.values()]
    index = InMemoryIndex(ids=list(projects), texts=texts, vectors=cached_vectors(texts))
    embedder, provider = get_embedder(), get_provider()
    total = 0.0

    for idea in ideas:
        key = idea_key(idea)
        if key not in profiles:
            print(f"{idea['id']}: no cached profile, run run_test_ideas first")
            continue
        profile = IdeaProfile.model_validate(profiles[key])
        query = idea_search_text(profile)
        hits = index.search(query, embedder.encode_one(query), TOP_K)[:MAX_COMPARED]
        covered, refs = set(), []
        for hit in hits:
            if hit.cosine < NO_SIMILAR_COSINE:  # same rule as the generation job
                continue
            ckey = f"{key}||{hit.id}||c{COMPARISON_VERSION}"
            if ckey not in comparisons:
                continue
            comp = load_comparison(comparisons[ckey])
            matched = [m.feature_name for m in comp.matches if m.status == "matched"]
            partial = [m.feature_name for m in comp.matches if m.status == "partial"]
            covered |= set(matched + partial)
            ex = extractions[hit.id]
            refs.append(
                SimilarProjectRef(
                    title=projects[hit.id]["title"],
                    batch="2022F",
                    summary=" ".join(x for x in (ex.get("problem"), ex.get("method")) if x)
                    or projects[hit.id]["abstract"][:600],
                    matched=matched,
                    partial=partial,
                )
            )
        features = [
            ScopeFeature(f.name, f.description, f.name not in covered)
            for f in profile.features
            if not f.is_generic
        ]
        classification, c_usage = suggest_category_sdgs(profile, provider=provider)
        total += c_usage.cost
        data = ProposalInput(
            title=idea["form"].get("title", idea["id"]),
            project_type="product_service",
            profile=profile,
            features=features,
            objectives=profile.objectives,
            members=[m.name for m in MEMBERS],
            primary_category=classification.primary_category,
            sdgs=[x.number for x in classification.sdgs],
            form={k: str(v) for k, v in idea["form"].items() if k != "title"},
            similar=refs,
        )
        folder = OUT / idea["id"]
        folder.mkdir(parents=True, exist_ok=True)
        cache = folder / "written.json"

        written, usage = write_proposal(data, provider)
        total += sum(u.cost for u in usage)
        problems = check_written(written)
        diagrams, d_usage, d_notes = make_diagrams(
            data.title, [f.title for f in written.features], written.methodology, folder, provider
        )
        total += sum(u.cost for u in d_usage)
        questions, q_usage = suggest_defense_questions(
            DefenseInput(
                title=data.title,
                objectives=data.objectives,
                features=[(f.title, f.distinctive) for f in written.features],
                methodology=written.methodology,
                tools=[t.name for t in written.tools],
                constraints=profile.constraints,
                score=0.0,
                band="see test report",
                similar=[(r.title, r.matched + r.partial) for r in refs],
            ),
            provider,
        )
        total += q_usage.cost
        gantt = draw_gantt(written.schedule, DEFAULT_MILESTONES, folder / "gantt.png")
        docx = render_docx(
            ProposalDocument(
                title=data.title,
                members=MEMBERS,
                project_type=data.project_type,
                primary_category=data.primary_category,
                sdgs=data.sdgs,
                background=written.background,
                literature=written.literature,
                problem=written.problem,
                features=written.features,
                tools=written.tools,
                methodology=written.methodology,
                diagrams=[Diagram(d.image, d.caption) for d in diagrams],
                planning_intro=written.planning_intro,
                gantt=gantt,
                schedule=written.schedule,
                references=written.references,
            ),
            folder / f"{idea['id']}_proposal.docx",
        )
        cache.write_text(json.dumps(asdict(written), indent=2, default=str), encoding="utf-8")
        (folder / "questions.json").write_text(
            json.dumps([q.model_dump() for q in questions], indent=2), encoding="utf-8"
        )
        print(
            f"{idea['id']} {data.title}: {len(written.features)} features "
            f"({sum(f.distinctive for f in written.features)} distinctive), "
            f"{len(written.schedule)} tasks, {len(diagrams)} diagrams, {len(questions)} questions, "
            f"refs {len(written.references)}; problems {problems}; notes "
            f"{written.notes + d_notes}\n   -> {docx}"
        )
    print(f"\nTotal cost this run: ${total:.4f}")


if __name__ == "__main__":
    main()
