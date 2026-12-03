"""Run the abstract extraction on the cleaned Batch 2022F data.

Results are saved outside the repository (they contain university data) in
~/.cache/ideascope/extractions_2022F.json. Projects already in that file are
skipped, so the run can be stopped and resumed without paying twice.

Run from backend/ (the provider comes from LLM_PROVIDER: mock or claude):
    python -m app.ai.evaluation.run_extraction \\
        --data ../../FYP_DATA_FOR_PROJECT/cleaned/projects_2022F.json --ids 2022F-05 2022F-26
    python -m app.ai.evaluation.run_extraction --data ... --all
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from app.ai.extraction import extract_abstract
from app.ai.providers.base import LLMError
from app.ai.providers.factory import get_provider

DEFAULT_OUTPUT = Path.home() / ".cache" / "ideascope" / "extractions_2022F.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=os.getenv("IDEASCOPE_DATA"), required=False)
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--ids", nargs="+", help="project ids, e.g. 2022F-05")
    selection.add_argument("--all", action="store_true", help="every project in the file")
    args = parser.parse_args()
    if not args.data:
        parser.error("give --data or set IDEASCOPE_DATA")

    projects = json.loads(Path(args.data).read_text(encoding="utf-8"))["projects"]
    if args.ids:
        wanted = set(args.ids)
        projects = [p for p in projects if p["id"] in wanted]
        missing = wanted - {p["id"] for p in projects}
        if missing:
            parser.error(f"unknown ids: {', '.join(sorted(missing))}")

    output = Path(args.output)
    results = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
    provider = get_provider()
    print(f"Provider: {provider.name}   projects: {len(projects)}   output: {output}\n")

    total_cost = 0.0
    for project in projects:
        if project["id"] in results and provider.name != "mock":
            print(f"  skip {project['id']} (already extracted)")
            continue
        try:
            extraction, usage = extract_abstract(
                project["title"], project["abstract"], project.get("sdg_raw", ""), provider
            )
        except LLMError as error:
            print(f"  FAIL {project['id']}: {error}")
            continue
        total_cost += usage.cost
        if provider.name != "mock":
            results[project["id"]] = {"title": project["title"], **extraction.model_dump()}
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        core = sum(not f.is_generic for f in extraction.features)
        print(
            f"  OK   {project['id']} {project['title'][:40]:40} "
            f"features {core} core / {len(extraction.features) - core} generic | "
            f"{extraction.primary_category} | SDGs {extraction.sdgs} | "
            f"{usage.input_tokens}+{usage.output_tokens} tokens ${usage.cost:.4f}"
        )
    print(f"\nTotal cost this run: ${total_cost:.4f}")


if __name__ == "__main__":
    main()
