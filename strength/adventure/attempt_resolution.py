"""Distinguish a route result from what the current party can still do.

Only the referee calls this after play. A deadline is an in-world event, never
the host's observation limit. A blank result contributes an interval, not zero.
"""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction as F

from .attempt_score import Checkpoint, Goal, decide
from .field_profiles import require
from .passage_score import TARGETS
from .survival_score import compare


class Outcome(StrEnum):
    MET = "met"
    FAILED = "failed"
    WITHDREW = "withdrew"
    MISSING = "missing"
    OPEN = "open"


@dataclass(frozen=True)
class Fact:
    # Unachieved fractions are split into confirmed impossibility and
    # the portion still sensitive to later action or missing observations.
    progress: Goal
    reason: str
    # Reaching a binding deadline, destroying the objective or another
    # irreversible loss. Exhausting an action list does not qualify.
    final_at: int | None = None
    # A recorded decision to leave the objective, with its own timestamp.
    # It cannot recall a courier or erase the independent actions of others.
    exit_at: int | None = None
    gap: str | None = None
    continuation: str | None = None

    def __post_init__(self):
        require(
            isinstance(self.progress, Goal)
            and type(self.reason) is str
            and bool(self.reason.strip()),
            "missing goal evidence",
        )
        require(
            all(
                v is None or type(v) is int and v >= 0
                for v in (self.final_at, self.exit_at)
            )
            and all(
                v is None or type(v) is str and bool(v.strip())
                for v in (self.gap, self.continuation)
            ),
            "bad evidence",
        )
        require(
            sum(
                x is not None
                for x in (self.exit_at, self.final_at, self.gap, self.continuation)
            )
            <= 1,
            "conflicting stop evidence",
        )
        p = self.progress
        if p.low == 1:
            require(
                self.exit_at is None
                and self.final_at is None
                and self.gap is None
                and self.continuation is None,
                "resolved goal relabelled",
            )
        elif self.final_at is not None:
            require(p.low == p.high, "final event with unresolved progress")
        else:
            require(p.low < p.high, "a missing action cannot be a confirmed loss")
            if self.exit_at is not None:
                require(p.needs_action, "cannot withdraw an autonomous consequence")

    def resolve(self, stop):
        require(isinstance(stop, Checkpoint), "missing original party")
        p = self.progress
        if p.low == 1:
            return Outcome.MET, p
        if self.final_at is not None:
            require(self.final_at <= stop.at, "premature final award")
            return Outcome.FAILED, p
        if self.exit_at is not None:
            require(
                self.exit_at <= stop.at
                and not stop.gap
                and stop.state == "active"
                and all(
                    v is False
                    for v in (stop.ally, stop.effects, stop.relief, stop.wait)
                ),
                "unproved voluntary stop",
            )
            return Outcome.WITHDREW, Goal(p.low, p.low, False)
        if (
            stop.gap
            or self.gap
            or stop.state in ("evidence-missing", "availability-unknown")
        ):
            # In particular, don't allow decide() to remove an unmeasured
            # option merely because *this route* later lost control.
            return Outcome.MISSING, Goal(p.low, p.high, False)
        if p.needs_action and stop.state in ("party-dead", "lost-control"):
            require(
                self.continuation is None, "continuation inconsistent with total loss"
            )
            return Outcome.FAILED, p
        require(
            self.continuation is not None
            or stop.state in ("death-saves", "ally", "effect", "relief", "wait"),
            "unclassified opportunity",
        )
        return Outcome.OPEN, p


def resolve(day, facts, stop):
    require(
        day in TARGETS
        and set(facts) == set(TARGETS[day])
        and all(isinstance(x, Fact) for x in facts.values()),
        "missing adjudication",
    )
    statuses = {}
    goals = {}
    for k, v in facts.items():
        statuses[k], goals[k] = v.resolve(stop)
    result = decide(day, goals, stop)
    require(
        all(
            (lo == hi)
            == (statuses[k] in (Outcome.MET, Outcome.FAILED, Outcome.WITHDREW))
            for k, lo, hi, _ in result.components
        ),
        "unsettled outcome lost",
    )
    return result, statuses


def contrast(left, right):
    """An unresolved gain in one seat can move the difference either way."""
    require(left.day == right.day, "different tasks")
    a, b = left.attempt
    c, d = right.attempt
    lo, hi = compare((a, b), (c, d))
    return {
        "low": lo,
        "high": hi,
        "confirmed": a - c,
        "participantRoom": b - a,
        "referenceRoom": d - c,
    }


def group(rows):
    require(bool(rows), "empty batch")
    total = {
        k: sum((r[k] for r in rows), F()) / len(rows)
        for k in ("low", "high", "confirmed", "participantRoom", "referenceRoom")
    }
    require(
        total["low"] == total["confirmed"] - total["referenceRoom"]
        and total["high"] == total["confirmed"] + total["participantRoom"],
        "lost uncertainty",
    )
    return {
        **total,
        "crossesZero": total["low"] < 0 < total["high"],
        "settled": total["low"] == total["high"],
    }
