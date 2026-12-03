"""Gantt chart of the project plan (pure code, matplotlib; no LLM).

Weeks are counted from the start of the FYP (week 1). The SSUET milestones
(proposal defense, technical documents, mid year evaluation, final defense) are
drawn as dashed vertical lines. Real calendar dates are not used yet because the
official SSUET dates are not known; the milestone weeks come from settings.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no screen on the server
import matplotlib.pyplot as plt


@dataclass
class Task:
    name: str
    start_week: int
    weeks: int
    owners: list[str] = field(default_factory=list)
    phase: str = ""

    @property
    def end_week(self) -> int:
        return self.start_week + self.weeks - 1


@dataclass
class Milestone:
    name: str
    week: int


# Provisional SSUET milestones in weeks from the FYP start (two semesters); admin can change
# them in settings ("fyp_milestones") once the official dates are known.
DEFAULT_MILESTONES = [
    Milestone("Proposal Defense", 3),
    Milestone("Technical Documents", 10),
    Milestone("Mid Year Evaluation", 18),
    Milestone("Final Defense", 34),
]

PHASE_COLOURS = ["#2E5C8A", "#4F8FBF", "#7FB3D5", "#5B9E6F", "#C9A227", "#B5651D", "#8E5EA2"]


_PYPLOT_LOCK = threading.Lock()  # pyplot keeps global state: one chart at a time


def draw_gantt(tasks: list[Task], milestones: list[Milestone], out: Path) -> Path:
    """Save the chart as a PNG and return its path (safe to call from several threads)."""
    with _PYPLOT_LOCK:
        return _draw_gantt(tasks, milestones, out)


def _draw_gantt(tasks: list[Task], milestones: list[Milestone], out: Path) -> Path:
    if not tasks:
        raise ValueError("a Gantt chart needs at least one task")
    phases = list(dict.fromkeys(t.phase or "Tasks" for t in tasks))
    colour = {p: PHASE_COLOURS[i % len(PHASE_COLOURS)] for i, p in enumerate(phases)}
    last_week = max([t.end_week for t in tasks] + [m.week for m in milestones])

    height = 1.2 + 0.36 * len(tasks)
    fig, ax = plt.subplots(figsize=(10, height), dpi=200)
    for row, task in enumerate(tasks):
        ax.barh(
            row,
            task.weeks,
            left=task.start_week - 0.5,
            height=0.6,
            color=colour[task.phase or "Tasks"],
            edgecolor="white",
        )
    for m in milestones:
        ax.axvline(m.week + 0.5, color="#C0392B", linestyle="--", linewidth=1)
        ax.text(
            m.week + 0.5,
            -0.9,
            m.name,
            rotation=0,
            ha="center",
            va="bottom",
            fontsize=7,
            color="#C0392B",
        )

    ax.set_yticks(range(len(tasks)))
    ax.set_yticklabels([t.name for t in tasks], fontsize=8)
    ax.invert_yaxis()
    ax.set_ylim(len(tasks) - 0.4, -1.4)
    ax.set_xlim(0.5, last_week + 1)
    step = 2 if last_week <= 40 else 4
    ax.set_xticks(range(1, last_week + 1, step))
    ax.set_xlabel("Week", fontsize=8)
    ax.tick_params(axis="x", labelsize=7)
    ax.grid(axis="x", color="#DDDDDD", linewidth=0.5)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if len(phases) > 1:
        handles = [plt.Rectangle((0, 0), 1, 1, color=colour[p]) for p in phases]
        ax.legend(
            handles,
            phases,
            fontsize=7,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.5 / max(height - 1.0, 1.0)),
            ncol=min(len(phases), 4),
            frameon=False,
        )
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out
