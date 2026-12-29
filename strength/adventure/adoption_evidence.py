"""Separate dated strategy discovery from comparable, denominator-backed observations.

This does not enrol actors or fund spells. A rules adapter must first establish
the actual printing, table permissions, growth history and present capability.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from fractions import Fraction
from typing import Literal

Kind = Literal["new", "held", "used"]


@dataclass(frozen=True)
class Window:
    edition: str
    combination: str
    start: date
    end: date
    rules_cutoff: date
    evidence_cutoff: date
    scope: str

    def __post_init__(self):
        if not (
            self.edition
            and self.scope
            and self.combination
            and self.start <= self.end <= self.evidence_cutoff
            and self.rules_cutoff <= self.evidence_cutoff
        ):
            raise ValueError("invalid date range or missing selection scope")


@dataclass(frozen=True)
class Observation:
    # unit is a stable, pseudonymous character, not a post or card revision.
    unit: str
    source: str
    edition: str
    combination: str
    scope: str
    kind: Kind
    at: date
    reported: date
    captured: date
    available: date | None
    table_since: date | None
    eligible: bool | None
    positive: bool | None
    # New / held choices are counted per character. Usage requires a distinct
    # opportunity ID shared by cross-posts, not one ID per report.
    opportunity: str | None = None
    already_owned: bool | None = None
    legal_opportunity: bool | None = None
    joint: bool | None = None
    executable: bool | None = None


@dataclass(frozen=True)
class Discovery:
    source: str
    edition: str
    combination: str
    proposed: date
    captured: date
    medium: Literal["preview", "publication", "model", "community"]

    def visible(self, window: Window):
        if (
            not self.source
            or self.proposed > self.captured
            or self.medium not in ("preview", "publication", "model", "community")
        ):
            raise ValueError("invalid discovery")
        return (self.edition, self.combination) == (
            window.edition,
            window.combination,
        ) and self.captured <= window.evidence_cutoff


def summarize(window: Window, observations, *, kind: Kind, complete_denominator=False):
    if kind not in ("new", "held", "used"):
        raise ValueError(kind)
    """New = first eligible opportunity per non-holder in this window.
    Held = snapshot at the end. Used = distinct executable opportunities.
    A source must independently attest coverage of negatives and reports.
    """
    reasons = Counter()
    grouped = {}
    pending = set()
    for x in observations:
        if not isinstance(x, Observation):
            raise TypeError("discovery is not a behavior observation")
        if x.kind != kind or (x.edition, x.combination, x.scope) != (
            window.edition,
            window.combination,
            window.scope,
        ):
            reasons["different_population"] += 1
            continue
        if x.reported > window.evidence_cutoff or x.captured > window.evidence_cutoff:
            reasons["not_known_at_cutoff"] += 1
            continue
        if not window.start <= x.at <= window.end or (
            kind == "held" and x.at != window.end
        ):
            reasons["outside_window"] += 1
            continue
        if x.reported < x.at or x.captured < x.reported:
            raise ValueError("discovery dates cannot stand in for behavioral reports")
        if not x.source or not x.unit or (kind == "used" and not x.opportunity):
            pending.add(("unlinked", len(pending)))
            reasons["missing_unit"] += 1
            continue
        if any(
            flag is not None and type(flag) is not bool
            for flag in (
                x.already_owned,
                x.legal_opportunity,
                x.joint,
                x.executable,
                x.eligible,
                x.positive,
            )
        ):
            raise ValueError("require an explicit boolean or unknown")
        identity = (x.unit, x.opportunity) if kind == "used" else (x.unit, None)
        if x.available is None or x.table_since is None:
            pending.add(identity)
            reasons["unknown_access"] += 1
            continue
        if x.available > window.rules_cutoff or x.at < max(x.available, x.table_since):
            reasons["not_yet_available"] += 1
            continue
        criteria = [x.eligible]
        if kind == "new":
            criteria.extend(
                [
                    x.legal_opportunity,
                    None if x.already_owned is None else not x.already_owned,
                ]
            )
        elif kind == "used":
            criteria.extend([x.joint, x.executable])
        if any(flag is False for flag in criteria):
            reasons["outside_denominator"] += 1
            continue
        if not all(flag is True for flag in criteria) or type(x.positive) is not bool:
            pending.add(identity)
            reasons["unknown_opportunity"] += 1
            continue
        entry = grouped.setdefault(identity, {})
        if x.at in entry:
            reasons["duplicate"] += 1
            if entry[x.at] != x.positive:
                pending.add(identity)
                reasons["conflict"] += 1
        if kind == "used" and entry and x.at not in entry:
            pending.add(identity)
            reasons["conflict"] += 1
        entry[x.at] = x.positive
    values = [obs[min(obs)] for who, obs in grouped.items() if who not in pending]
    p = sum(values)
    n = len(values)
    return {
        "kind": kind,
        "numerator": p,
        "denominator": n,
        "pending": len(pending),
        "excluded": dict(reasons),
        "rate": Fraction(p, n)
        if n and complete_denominator is True and not pending
        else None,
        "rankEligible": False,
    }
