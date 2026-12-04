"""Admin Proposal Reviewer (Agent 2, Feature 5): the system's recommendation (pure code).

The recommendation uses the committee's own words (accept / accept with
modifications / major revision) and lists every reason with its evidence. It is
decided by code, not by the LLM, so the same proposal always gets the same
recommendation and the committee can see exactly why. The system never
recommends "disapproved": rejecting a proposal is the committee's decision.

Rules (provisional thresholds, like the risk bands):
- high-risk similarity to a past project            -> major revision
- primary category quota full                       -> major revision
- warning-band similarity                           -> accept with modifications
- an SDG quota full                                 -> accept with modifications
- possible duplicate of another proposal this batch -> accept with modifications
- nearly full quotas and moderately similar batch proposals are shown as notes only.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ai.classification import QuotaWarning

SAME_BATCH_SIMILAR = 0.70  # listed for the admin; the student only sees "a similar idea exists"
SAME_BATCH_DUPLICATE = 0.85  # possible duplicate: the committee should compare both groups

LABELS = {0: "accept", 1: "accept_with_modifications", 2: "major_revision"}
MAX_NAMED = 3  # same-batch ideas named in the recommendation; the rest are counted

LABEL_TEXT = {
    "accept": "Accept",
    "accept_with_modifications": "Accept with Modifications",
    "major_revision": "Major Revision",
}


@dataclass
class SameBatchMatch:
    proposal_id: int
    title: str
    group_name: str
    status: str
    cosine: float

    @property
    def possible_duplicate(self) -> bool:
        return self.cosine >= SAME_BATCH_DUPLICATE


@dataclass
class Recommendation:
    label: str
    reasons: list[str]
    notes: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return LABEL_TEXT[self.label]

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "text": self.text,
            "reasons": self.reasons,
            "notes": self.notes,
        }


def recommend(
    score: float,
    band: str,
    closest_title: str | None,
    no_similar_project: bool,
    quota: list[QuotaWarning],
    same_batch: list[SameBatchMatch],
) -> Recommendation:
    issues: list[tuple[int, str]] = []
    notes: list[str] = []
    closest = f"'{closest_title}'" if closest_title else "a past project"

    if band == "high_risk":
        issues.append(
            (
                2,
                (
                    f"Very similar to the past project {closest} (similarity {score:.0f}/100, "
                    "high risk). The matched features should be changed or replaced."
                ),
            )
        )
    elif band == "warning":
        issues.append(
            (
                1,
                (
                    f"Partly similar to the past project {closest} (similarity {score:.0f}/100). "
                    "The distinctive features should be strengthened."
                ),
            )
        )

    for w in quota:
        if w.kind == "category" and w.level == "full":
            issues.append((2, f"Category quota: {w.message}"))
        elif w.level == "full":
            issues.append((1, f"SDG quota: {w.message} The group should drop or replace it."))
        else:
            notes.append(w.message)

    # same-batch ideas: the closest few by name, the rest counted (the full list is in the
    # "Similar ideas in this batch" table of the review page)
    duplicates = [m for m in same_batch if m.possible_duplicate]
    similar = [m for m in same_batch if not m.possible_duplicate]

    def line(m) -> str:
        return f"'{m.title}' (group {m.group_name}, status {m.status}, cosine {m.cosine:.2f})"

    if duplicates:
        named = "; ".join(line(m) for m in duplicates[:MAX_NAMED])
        more = len(duplicates) - MAX_NAMED
        extra = f" and {more} more" if more > 0 else ""
        word = "proposal" if len(duplicates) == 1 else "proposals"
        text = (
            f"Possible duplicate of {len(duplicates)} other {word} in this batch: "
            f"{named}{extra}. The committee should compare them."
        )
        issues.append((1, text))
    for m in similar[:MAX_NAMED]:
        notes.append(f"Similar idea in this batch: {line(m)}.")
    if len(similar) > MAX_NAMED:
        notes.append(f"{len(similar) - MAX_NAMED} more similar ideas in this batch.")

    if not issues:
        if no_similar_project:
            reason = "No closely related past project was found, and no quota is full."
        else:
            reason = (
                f"Low similarity to past projects (highest {score:.0f}/100, {closest}), "
                "and no quota is full."
            )
        return Recommendation("accept", [reason], notes)
    level = max(severity for severity, _ in issues)
    ordered = [text for _, text in sorted(issues, key=lambda i: -i[0])]
    return Recommendation(LABELS[level], ordered, notes)
