"""Beliefs of a pursuer. Only an observation, never the true unseen cell, changes the destination."""

from dataclasses import dataclass

from .chain_catalog import require
from .watchhouse_street import GROUND, RIM

HATCH = 40
SIDE = (72, 80, 90, 98)
END = 110


@dataclass(frozen=True)
class Rule:
    # A checkpoint is a known place to look, not a new target lock.
    route: bool = True
    cautious: bool = False
    open_lip: bool = False
    branch: int = GROUND
    pace: int = 5
    patrol: int = 5
    shared: bool = True
    watch_from_roof: bool = False
    admit: bool = True
    gift: str = "grip"
    extra: bool = False
    allow: str = "line"

    def __post_init__(self):
        require(
            self.gift in ("grip", "save", "corner", "early")
            and self.allow in ("line", "foot", "late"),
            "unknown aid",
        )
        require(
            self.branch in (GROUND, 72, END)
            and self.patrol in (3, 4, 5)
            and self.pace in (3, 4, 5),
            "unsupported route",
        )


RULES = {
    "follow": Rule(),
    "scan": Rule(cautious=True),
    "window": Rule(open_lip=True),
    "blind-street": Rule(branch=END),
    "no-lead": Rule(route=False),
    "first-bend": Rule(branch=72),
    "single-file": Rule(shared=False),
    "save": Rule(pace=3),
    "last": Rule(pace=4),
    "reserve": Rule(gift="save"),
    "corner": Rule(gift="corner"),
    "aid": Rule(gift="early", extra=True),
    "early": Rule(gift="early"),
    "rescue": Rule(gift="save", extra=True),
    "divert": Rule(gift="corner", extra=True),
    "foot": Rule(gift="early", extra=True, allow="foot"),
    "late": Rule(gift="early", extra=True, allow="late"),
    "post": Rule(watch_from_roof=True),
    "immediate": Rule(admit=False),
    "guard": Rule(patrol=4),
    "two": Rule(patrol=4, pace=4),
    "guard-aid": Rule(patrol=4, extra=True, gift="early"),
    "two-aid": Rule(patrol=4, pace=4, extra=True, gift="early"),
}


def visible(guard, actor, rule, side=SIDE):
    if guard > actor:
        return visible(actor, guard, rule, side)
    return not (
        guard <= HATCH - int(rule.open_lip) < actor
        or any(guard < corner < actor for corner in (RIM, GROUND, *side))
    )


def next_view(guard, rule):
    # Once the guard can look out, the actual rope laid on the roof
    # points to the edge. Only there can one see the vertical drop.
    if guard <= HATCH:
        return HATCH + 1
    if guard < RIM:
        return RIM
    if guard < GROUND:
        return GROUND
    if guard < rule.branch:
        return min(x for x in (*SIDE, END) if x > guard)
    return guard


@dataclass
class Trail:
    mode: str = "pursuit"
    goal: int | None = None
    seen: int | None = None
    breaks: int = 0
    resumed: int = 0

    def observe(self, cell):
        require(self.mode in ("pursuit", "search"), "inactive observer")
        self.seen = cell
        back = self.mode == "search"
        if back:
            self.resumed += 1
        self.mode = "pursuit"
        self.goal = None
        return back

    def lost(self, guard, rule, *, fork=None):
        # For a successful escape past a branching street, even someone
        # arriving at the bend cannot infer the chosen branch from the map.
        require(self.mode == "pursuit", "duplicate escape")
        self.breaks += 1
        self.mode = "search"
        if not rule.route:
            self.goal = guard
        elif guard < rule.branch:
            self.goal = next_view(guard, rule)
        else:
            self.goal = max(guard, fork) if fork is not None else next_view(guard, rule)
        if self.goal == guard:
            self.mode = "cold"

    def inspect(self, guard, rule):
        require(
            self.mode == "search" and guard <= self.goal,
            "blind continuation past the next search point",
        )
        if guard == self.goal:
            self.goal = next_view(guard, rule)
            if self.goal == guard:
                self.mode = "cold"
