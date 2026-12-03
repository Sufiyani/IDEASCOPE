"""Diagrams for the proposal: Claude writes PlantUML code, PlantUML renders PNG images.

Text LLMs cannot draw. Claude writes three diagrams as PlantUML code (use case,
architecture, activity); PlantUML (Java, offline) renders them. When the code has
a syntax error, the error line goes back to Claude for a fix, at most
MAX_FIXES times; a diagram that still fails is left out and noted, so one bad
diagram never stops the proposal.

Safety: the code comes from an LLM that has read student text, so it is never
trusted. Lines that could read files or URLs (!include, !import, %load_json,
...) are removed, and PlantUML runs with the SANDBOX security profile, without
network, and with a time limit.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.ai.providers.base import LLMProvider, LLMUsage

PROMPT_FILE = Path(__file__).parent / "prompts" / "diagrams.md"
PLANTUML_JAR = os.getenv("PLANTUML_JAR", "/opt/plantuml/plantuml.jar")
TIMEOUT_SECONDS = 60
MAX_FIXES = 2

DiagramKind = Literal["use_case", "architecture", "activity"]
# directives that can read files, URLs or environment values, or change the renderer
UNSAFE = re.compile(
    r"^\s*(!|%)(include|import|theme|pragma|load_|getenv|filename|dirpath)", re.IGNORECASE
)
UNSAFE_ANYWHERE = re.compile(r"(https?://|file:|%getenv|%load_json|\$\{)", re.IGNORECASE)


class DiagramCode(BaseModel):
    kind: DiagramKind
    caption: str
    code: str


class DiagramSet(BaseModel):
    diagrams: list[DiagramCode]

    @classmethod
    def example(cls) -> DiagramSet:
        """A realistic answer, returned by the mock provider."""
        return cls(
            diagrams=[
                DiagramCode(
                    kind="use_case",
                    caption="Use case diagram of the proposed system",
                    code="@startuml\nleft to right direction\nactor Patient\n"
                    "Patient --> (Upload X-ray)\nPatient --> (View diagnosis)\n@enduml",
                ),
                DiagramCode(
                    kind="architecture",
                    caption="System architecture of the proposed system",
                    code='@startuml\ncomponent "Mobile App" as app\ncomponent "Backend API" as api\n'
                    'component "Detection Model" as model\ndatabase "Database" as db\n'
                    "app --> api : HTTPS\napi --> model : image\napi --> db : results\n@enduml",
                ),
                DiagramCode(
                    kind="activity",
                    caption="Main workflow of the patient",
                    code="@startuml\nstart\n:Upload X-ray;\n:Model analyses image;\n"
                    "if (Disease found?) then (yes)\n:Show disease and advice;\nelse (no)\n"
                    ":Show healthy result;\nendif\nstop\n@enduml",
                ),
            ]
        )


class DiagramFix(BaseModel):
    code: str

    @classmethod
    def example(cls) -> DiagramFix:
        return cls(code="@startuml\nactor User\nUser --> (Use the system)\n@enduml")


@dataclass
class RenderedDiagram:
    kind: str
    caption: str
    code: str
    image: Path


class RenderError(RuntimeError):
    def __init__(self, message: str, line: int | None = None):
        super().__init__(message)
        self.line = line


def sanitize(code: str) -> str:
    """Drop unsafe lines and make sure the code is one @startuml ... @enduml block."""
    lines = [
        line
        for line in code.replace("\r\n", "\n").split("\n")
        if not UNSAFE.match(line) and not UNSAFE_ANYWHERE.search(line)
    ]
    body = [ln for ln in lines if ln.strip().lower() not in ("@startuml", "@enduml")]
    # smetana: PlantUML's built-in layout engine, so Graphviz is not needed
    return "\n".join(["@startuml", "!pragma layout smetana", *body, "@enduml"]) + "\n"


def render(code: str, out: Path, jar: str = PLANTUML_JAR) -> Path:
    """Render sanitized PlantUML code to a PNG file, or raise RenderError."""
    if not Path(jar).is_file():
        raise RenderError(f"PlantUML not found at {jar} (set PLANTUML_JAR)")
    cmd = [
        "java",
        "-Djava.awt.headless=true",
        "-DPLANTUML_SECURITY_PROFILE=SANDBOX",
        "-jar",
        jar,
        "-tpng",
        "-pipe",
        "-failfast2",
        "-stdrpt:1",
    ]
    try:
        result = subprocess.run(
            cmd,
            input=code.encode("utf-8"),
            check=False,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as exc:
        raise RenderError("PlantUML timed out") from exc
    if result.returncode != 0 or not result.stdout.startswith(b"\x89PNG"):
        report = result.stderr.decode("utf-8", "replace")
        match = re.search(r"lineNumber=(\d+)", report)
        line = int(match.group(1)) if match else None
        label = re.search(r"label=(.*)", report)
        raise RenderError(label.group(1).strip() if label else report.strip()[:300], line)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(result.stdout)
    return out


def build_diagram_message(title: str, features: list[str], methodology: list[str]) -> str:
    return "\n".join(
        [
            f"Title: {title}",
            "Final Scope features:",
            *[f"- {f}" for f in features],
            "",
            "Methodology:",
            *methodology,
        ]
    )


def _fix_message(d: DiagramCode, code: str, error: RenderError) -> str:
    where = ""
    if error.line:
        lines = code.split("\n")
        if 0 < error.line <= len(lines):
            where = f"\nThe error is on this line: {lines[error.line - 1]}"
    return (
        f"This PlantUML {d.kind} diagram does not render. Error: {error}.{where}\n"
        "Return the corrected code only, following the same rules.\n\n" + code
    )


def make_diagrams(
    title: str,
    features: list[str],
    methodology: list[str],
    out_dir: Path,
    provider: LLMProvider,
    jar: str = PLANTUML_JAR,
) -> tuple[list[RenderedDiagram], list[LLMUsage], list[str]]:
    """Write, render and (if needed) fix the diagrams; returns images, usage and notes."""
    system = PROMPT_FILE.read_text(encoding="utf-8")
    answer, usage = provider.complete_json(
        task="proposal_diagrams",
        system=system,
        user=build_diagram_message(title, features, methodology),
        output_model=DiagramSet,
        effort="medium",
    )
    usages, notes, rendered = [usage], [], []
    for n, d in enumerate(answer.diagrams[:3], start=1):
        code = sanitize(d.code)
        for attempt in range(MAX_FIXES + 1):
            try:
                image = render(code, out_dir / f"diagram_{n}_{d.kind}.png", jar)
                rendered.append(RenderedDiagram(d.kind, d.caption.strip(), code, image))
                break
            except RenderError as error:
                if attempt == MAX_FIXES or "not found" in str(error) or "timed out" in str(error):
                    notes.append(f"{d.kind} diagram left out: {error}")
                    break
                fix, u = provider.complete_json(
                    task="proposal_diagram_fix",
                    system=system,
                    user=_fix_message(d, code, error),
                    output_model=DiagramFix,
                    effort="low",
                )
                usages.append(u)
                code = sanitize(fix.code)
    return rendered, usages, notes
