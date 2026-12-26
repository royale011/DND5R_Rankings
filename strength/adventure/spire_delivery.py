"""Independent receipts for L7 access and the original party's arrival at P1.

Input is an ordered history of verified changes, never a plan or a sum over
alternative branches. Upstream determines tactical feasibility.
"""

from dataclasses import dataclass

from strength.adventure import mission_registry as tasks
from strength.adventure import spire_link as link
from strength.adventure.chain_catalog import require

ALL = link.SEATS
TRAVEL = ("ship", "flight", "door", "pad", "teleport")


@dataclass(frozen=True)
class Event:
    second: int
    action: str
    people: frozenset[int] = frozenset()
    carried: frozenset[int] = frozenset()

    def __post_init__(self):
        require(
            type(self.second) is int
            and self.second >= 0
            and self.action
            in (
                *TRAVEL,
                "clear",
                "blocked",
                "board",
                "return",
                "down",
                "dead",
                "revived",
                "up",
            ),
            "unverified event",
        )
        require(
            all(
                type(s) is frozenset and s <= ALL and all(type(v) is int for v in s)
                for s in (self.people, self.carried)
            ),
            "nonmember",
        )
        require(
            bool(self.people) == (self.action not in ("clear", "blocked"))
            and self.carried <= self.people,
            "missing participants",
        )
        require(
            not self.carried
            or self.action in ("ship", "board", "flight", "door", "teleport", "return"),
            "cannot be carried",
        )


@dataclass(frozen=True)
class Receipt:
    dock: int | None
    boarded: frozenset[int]
    ascent: int | None
    upper: frozenset[int]
    down: frozenset[int]
    dead: frozenset[int]
    elapsed: int
    dock_closed: bool
    ascent_closed: bool

    @property
    def results(self):
        return {
            "dock": True
            if self.dock is not None
            else False
            if self.dock_closed
            else None,
            "ascent": True
            if self.ascent is not None
            else False
            if self.ascent_closed
            else None,
        }

    @property
    def score(self):
        return tasks.current(16, "spire").value(self.results)


def evaluate(events, *, dock_closed=False, ascent_closed=False):
    """clear = actual opportunity to dock, including neutralization of all
    threats for long enough. A closed negative needs independent proof that
    the opportunity has ended. The observation clock is not a deadline.
    """
    require(type(dock_closed) is type(ascent_closed) is bool, "unknown closure")
    clear = together = None
    available = False
    upper, aboard, boarded, dead, down = (set() for _ in range(5))
    elapsed = 0
    for e in events:
        require(type(e) is Event and e.second >= elapsed, "event ordering")
        elapsed = e.second
        action, people = e.action, e.people
        require(
            (people <= dead if action == "revived" else not people & dead),
            "invalid vital status",
        )
        if action == "clear":
            if clear is None:
                clear = elapsed
            available = True
        elif action == "blocked":
            available = False
        elif action == "down":
            require(not people & down, "already down")
            down.update(people)
        elif action == "dead":
            dead.update(people)
            down.difference_update(people)
        elif action == "up":
            require(people <= down, "not down")
            down.difference_update(people)
        elif action == "revived":
            dead.difference_update(people)
        else:
            require(
                people & down <= e.carried, "incapacitated without verified assistance"
            )
            if action in ("return", "pad"):
                require(action != "pad" or len(people) == 1, "individual action")
            if action == "door":
                require(len(people) <= 2 and people - e.carried, "missing caster")
            if action == "return":
                require(people <= upper, "no descent from here")
                upper.difference_update(people)
            else:
                require(not people & upper, "already at P1")
                if action == "board":
                    require(
                        available and not people & aboard,
                        "unsafe or duplicate boarding",
                    )
                    aboard.update(people)
                    boarded.update(people)
                else:
                    if action == "ship":
                        require(people <= aboard, "not on ship")
                    aboard.difference_update(people)
                    upper.update(people)
        if together is None and upper == ALL and not dead:
            together = elapsed
    return Receipt(
        clear,
        frozenset(boarded),
        together,
        frozenset(upper),
        frozenset(down),
        frozenset(dead),
        elapsed,
        dock_closed,
        ascent_closed,
    )


def crossing(team, site, log, *, start=0):
    """Translate a paid quiet-site trace. No inferred clearance. Never take
    another route's completed log, slot balance or recovery as evidence.
    """
    require(type(start) is int and start >= 0 and type(log) is link.Log, "missing log")
    steps = tuple((action, i, p) for when, action, i, p in log.actions)
    require(link.trace(team, site, steps) == log, "unpaid or different trip")
    events = []
    at = set()
    for second, kind, i, p in log.actions:
        if kind in ("rite", "activate"):
            continue
        group = frozenset([i] if p is None else [i, p])
        to = "return" if i in at else "pad" if kind == "ride" else "door"
        events.append(Event(start + second, to, group))
        at.symmetric_difference_update(group)
    require(at == ALL, "not the whole party")
    return tuple(events)
