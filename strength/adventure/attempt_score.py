"""Adjudicate one continuous attempt after play. No calls back into any controller."""

from dataclasses import dataclass
from fractions import Fraction as F

from .field_profiles import require
from .passage_score import TARGETS
from .survival_score import compare


@dataclass(frozen=True)
class Member:
    name: str
    location: str
    hp: int
    dead: bool
    stable: bool
    able: bool | None
    safe: bool | None

    def __post_init__(self):
        require(
            all(type(x) is str and x for x in (self.name, self.location))
            and type(self.hp) is int
            and self.hp >= 0,
            "unidentified position or health",
        )
        require(
            type(self.dead) is bool
            and type(self.stable) is bool
            and all(v is None or type(v) is bool for v in (self.able, self.safe)),
            "missing or invalid life evidence",
        )
        require(
            not (self.hp and (self.dead or self.stable))
            and not (self.dead and self.stable)
            and not (self.able and not self.hp)
            and not (self.safe and not (self.stable or self.hp)),
            "impossible final state",
        )

    @property
    def unresolved(self):
        return self.hp == 0 and not (self.dead or self.stable)


@dataclass(frozen=True)
class Checkpoint:
    """An absence of further actions must be witnessed for the entire roster.
    True/False/None mean present, checked absent, and unverified respectively.
    """

    at: int
    names: tuple[str, ...]
    members: tuple[Member, ...]
    # Hostile control of the unfinished objective, not just a living enemy.
    contested: bool | None
    # A participant elsewhere, an independent ally, an earlier payment, or
    # a protected wait that can still affect this episode keeps it open.
    ally: bool | None
    effects: bool | None
    relief: bool | None
    wait: bool | None
    # An engine pause, missing branch, time cap or incomplete observation.
    gap: str | None

    def __post_init__(self):
        require(
            type(self.at) is int
            and self.at >= 0
            and isinstance(self.names, tuple)
            and isinstance(self.members, tuple)
            and len(self.names) == len(set(self.names)) == len(self.members) == 4
            and all(isinstance(m, Member) for m in self.members)
            and set(self.names) == {m.name for m in self.members},
            "incomplete original team",
        )
        require(
            all(
                v is None or type(v) is bool
                for v in (
                    self.contested,
                    self.ally,
                    self.effects,
                    self.relief,
                    self.wait,
                )
            )
            and (self.gap is None or type(self.gap) is str and self.gap.strip()),
            "untyped end evidence",
        )

    @property
    def state(self):
        if self.gap is not None:
            return "unobserved"
        if any(m.unresolved for m in self.members):
            return "death-saves"
        if any(m.able for m in self.members):
            return "active"
        # A temporary incapacity at positive HP does not prove exhaustion.
        if any(m.hp > 0 or m.able is None for m in self.members):
            return "availability-unknown"
        for name, flag in (
            ("ally", self.ally),
            ("effect", self.effects),
            ("relief", self.relief),
            ("wait", self.wait),
        ):
            if flag is True:
                return name
        if None in (self.ally, self.effects, self.relief, self.wait, self.contested):
            return "evidence-missing"
        if all(m.dead for m in self.members):
            return "party-dead"
        return "lost-control" if self.contested else "uncontested"

    @property
    def survival(self):
        return F(25 * sum(m.safe is True for m in self.members)), F(
            25 * sum(not m.dead for m in self.members)
        )


@dataclass(frozen=True)
class Goal:
    """Fractions of an objective (0..1), not points. Only future gains
    requiring a new action by this party may disappear at a terminal stop."""

    low: F
    high: F
    needs_action: bool

    def __post_init__(self):
        require(
            all(type(v) in (int, F) for v in (self.low, self.high))
            and 0 <= self.low <= self.high <= 1
            and type(self.needs_action) is bool
            and (not self.needs_action or self.low < self.high),
            "unbound goal",
        )

    def at(self, state):
        if self.needs_action and state in ("lost-control", "party-dead"):
            return self.low, self.low
        return self.low, self.high


@dataclass(frozen=True)
class Award:
    day: str
    state: str
    components: tuple
    survival: tuple

    @property
    def attempt(self):
        return tuple(sum((part[i] for part in self.components), F()) for i in (1, 2))

    @property
    def extended(self):
        return tuple(sum((part[i] for part in self.components), F()) for i in (1, 3))

    @property
    def settled(self):
        a, b = self.attempt
        return a if a == b else None


def decide(day, goals, checkpoint):
    """The main result is .attempt. Preserve .extended as a sensitivity check."""
    require(
        day in TARGETS
        and set(goals) == set(TARGETS[day])
        and isinstance(checkpoint, Checkpoint),
        "missing objective or unknown card",
    )
    state = checkpoint.state
    parts = []
    for key, (num, den, _) in TARGETS[day].items():
        part = goals[key]
        require(isinstance(part, Goal), "expected explicit objective interval")
        lo, hi = part.at(state)
        weight = F(num, den)
        parts.append((key, weight * lo, weight * hi, weight * part.high))
    require(
        sum(F(n, d) for n, d, _ in TARGETS[day].values()) == 100, "incorrect weights"
    )
    return Award(day, state, tuple(parts), checkpoint.survival)


def pair(left, right):
    require(
        isinstance(left, Award) and isinstance(right, Award) and left.day == right.day,
        "different questions",
    )
    return {
        name: compare(getattr(left, name), getattr(right, name))
        for name in ("attempt", "extended", "survival")
    }
