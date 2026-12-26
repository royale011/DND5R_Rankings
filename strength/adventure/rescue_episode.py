"""End a specific effort without inferring anyone's ultimate fate.

Scene code has to establish the complete history, the actors, and the bounds.
This module cannot turn a stopped simulation into a defeated party.
"""

from dataclasses import dataclass
from enum import Enum

from strength.adventure.chain_catalog import require
from strength.adventure.rescue_window import Checkpoint, Rescue


class Channel(Enum):
    SELF = "self"
    TEAM = "team"
    ALLY = "autonomous"
    EFFECT = "active-effect"
    INCOMING = "incoming"
    RETURN = "return"
    RETRY = "permitted-regroup"


class State(Enum):
    EXHAUSTED = "no-remaining-action"
    POSSIBLE = "possible"
    STARTED = "already-started"
    GAP = "unverified"


class Verdict(Enum):
    RESCUED = "met"
    RULED_OUT = "explicit-failure"
    EXPIRED = "deadline"
    ENDED = "effort-ended"
    CONTINUE = "continue"
    UNKNOWN = "unknown"

    def value_for_task(self):
        if self in (Verdict.CONTINUE, Verdict.UNKNOWN):
            return None
        return self is Verdict.RESCUED


@dataclass(frozen=True, slots=True)
class Limit:
    """Only an actual requirement for this objective. No sampler cutoff."""

    last: int
    inclusive: bool
    source: str

    def __post_init__(self):
        require(
            type(self.last) is int
            and self.last >= 0
            and type(self.inclusive) is bool
            and text(self.source),
            "invalid deadline",
        )

    def in_time(self, when):
        require(type(when) is int and when >= 0, "bad clock")
        return when < self.last or (self.inclusive and when == self.last)


def text(s):
    return type(s) is str and bool(s.strip())


@dataclass(frozen=True, slots=True)
class Check:
    """Earliest possible *effective* intervention, measured from the same origin.

    Multiple helpers may share one channel. A negative observation about one
    helper never discharges an obligation to check the other helpers.
    """

    channel: Channel
    state: State
    reason: str
    earliest: int | None = None

    def __post_init__(self):
        require(
            isinstance(self.channel, Channel)
            and isinstance(self.state, State)
            and text(self.reason),
            "unidentified support",
        )
        require(
            self.earliest is None
            or (
                type(self.earliest) is int
                and self.earliest >= 0
                and self.state in (State.STARTED, State.POSSIBLE)
            ),
            "uncertain earliest intervention",
        )


@dataclass(frozen=True, slots=True)
class Episode:
    """One route, one objective, one named beneficiary. Never pool controls.

    'interrupted' requires a real break in action (e.g. control of an active
    battlefield was lost). Only scene evidence can authorize it. An unbroken
    safe wait is a continuation. 'complete' covers the observed history, not
    all possible future outcomes. Incomplete evidence blocks failure.
    """

    route: str
    beneficiary: str
    tick: int
    checks: tuple[Check, ...]
    complete: bool
    interrupted: str | None = None
    limit: Limit | None = None
    explicit_failure: str | None = None

    def __post_init__(self):
        require(
            text(self.route)
            and text(self.beneficiary)
            and type(self.tick) is int
            and self.tick >= 0
            and type(self.complete) is bool,
            "incomplete scene",
        )
        require(
            type(self.checks) is tuple
            and all(isinstance(t, Check) for t in self.checks),
            "checks not declared",
        )
        require(
            all(t.earliest is None or t.earliest >= self.tick for t in self.checks),
            "receipt needed for past intervention",
        )
        require(self.limit is None or isinstance(self.limit, Limit), "unverified limit")
        require(
            all(
                x is None or text(x) for x in (self.interrupted, self.explicit_failure)
            ),
            "missing reason",
        )

    def decide(self, *, achieved_at=None):
        """A completed living rescue cannot be taken back by a later casualty."""
        if achieved_at is not None:
            require(
                type(achieved_at) is int
                and 0 <= achieved_at <= self.tick
                and self.explicit_failure is None,
                "contradictory achievement",
            )
            if self.limit is None or self.limit.in_time(achieved_at):
                return Verdict.RESCUED
        if not self.complete:
            return Verdict.UNKNOWN
        if self.explicit_failure is not None:
            return Verdict.RULED_OUT
        if self.limit is not None and not self.limit.in_time(self.tick):
            return Verdict.EXPIRED
        current = [
            t
            for t in self.checks
            if self.limit is None
            or t.earliest is None
            or self.limit.in_time(t.earliest)
        ]
        if any(t.state in (State.STARTED, State.POSSIBLE) for t in current):
            return Verdict.CONTINUE
        if any(t.state == State.GAP for t in current):
            return Verdict.UNKNOWN
        if {t.channel for t in self.checks} != set(Channel) or self.interrupted is None:
            return Verdict.UNKNOWN
        return Verdict.ENDED


def assess(history: Rescue, plans: tuple[Episode, ...], *, escort=None):
    """For an escort, supply the promised presence and delivery masks.

    Do not convert this return into a life record. In particular, ENDED
    leaves stable people in danger in the original status.open mask.
    """
    require(isinstance(history, Rescue) and type(plans) is tuple, "missing route")
    a = history.rescue
    end = history.later or a
    require(
        isinstance(end, Checkpoint) and len(plans) == len(a.roster), "missing people"
    )
    require(
        all(
            isinstance(p, Episode)
            and p.route == a.route
            and p.tick == end.tick
            and p.beneficiary == name
            for p, name in zip(plans, a.roster, strict=True)
        ),
        "unrelated case or beneficiary",
    )
    if escort is None:
        achieved = history.accepted().safe
        at = a.tick
    else:
        require(
            type(escort) is tuple and len(escort) == 2, "missing endpoint conditions"
        )
        states = history.escort(present=escort[0], conditions_met=escort[1])
        achieved = sum(
            1 << j for j, name in enumerate(a.roster) if states[name] is True
        )
        at = end.tick
    return {
        p.beneficiary: p.decide(achieved_at=at if achieved >> i & 1 else None)
        for i, p in enumerate(plans)
    }


def task(verdicts):
    require(
        isinstance(verdicts, dict)
        and verdicts
        and all(text(n) and isinstance(v, Verdict) for n, v in verdicts.items()),
        "bad assessment",
    )
    return {n: v.value_for_task() for n, v in verdicts.items()}
