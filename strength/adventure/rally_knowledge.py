"""Only facts the party could discuss before lifting the fragment.

Information, consent and competence are independent. The decision layer
does not receive the board, enemies, initiative, seed or scoring function.
"""

from dataclasses import dataclass

from .chain_catalog import require
from .timely_aid import methods


@dataclass(frozen=True)
class Brief:
    rumor: bool = True
    hollow: bool = False
    warning: bool = False
    countdown: bool = False
    defends: bool = False
    spent: int = 0
    grants: tuple = ()

    def __post_init__(self):
        require(self.warning == self.countdown == self.defends, "partial host speech")
        require(self.spent in (0, 1) and bool(self.spent) == bool(self.grants), "unpaid gift")


@dataclass(frozen=True)
class Secrets:
    """Appendix C evidence supplied as a chronological party record."""

    linked: bool = False
    learned: tuple = ()
    used: tuple = ()

    def __post_init__(self):
        require(
            len(set(self.learned)) == len(self.learned)
            and len(set(self.used)) == len(self.used)
            and set(self.used) <= set(self.learned)
            and (self.linked or not self.used),
            "invalid secret register",
        )

    def share(self, attendees, consent=(), *, friends=False, rumor=True, hollow=False):
        require(
            len(set(consent)) == len(consent)
            and set(consent) <= set(attendees)
            and len(set(attendees)) == len(attendees)
            and attendees,
            "absent speaker",
        )
        available = [k for k in self.learned if k not in self.used]
        if consent:
            require(self.linked and available, "no unspent secret")
        # The RAW gift replaces the normal benefit (party advantage).
        next_state = Secrets(True, self.learned, (*self.used, available[-1])) if consent else self
        warn = friends or len(consent) >= 2
        return next_state, Brief(
            rumor, hollow, warn, warn, warn, int(bool(consent)), tuple(attendees) if consent else ()
        )


@dataclass(frozen=True)
class Ally:
    seat: int
    speed: int
    climb: bool
    swift: bool
    word: bool
    touch: bool
    lay: bool
    conscious: bool
    independent: bool
    tough: bool
    hp: int

    def aid(self):
        return self.word or self.touch or self.lay


def describe(p):
    options = dict(methods(p, current=False, main=True, bonus=True))
    fall = "Feather Fall" in p.available and any(p.slots) and not p.silenced
    # The actor can plan a descent. This is not a promise to survive it.
    return Ally(
        p.i,
        p.speed,
        bool(p.h.climbing),
        bool(p.h.entry.seat.swift),
        bool(options.keys() & {"word", "mass"}),
        bool(options.keys() & {"touch", "heal"}),
        bool(options.keys() & {"lay", "hands"}),
        p.awake and p.can_move,
        bool(p.h.climbing or fall),
        p.hp * 2 > p.life.maximum,
        p.hp,
    )


def ETA(ally, horizontal, *, prone=False):
    """Earliest own turn at the upper lip with a usable action.
    A tied line is known. No roll or enemy activation time is predicted.
    Speed is spent on rising first. Touch may require walking onto the floor.
    """
    if not ally.conscious or not ally.aid() or ally.speed <= 0:
        return None
    climb = 15 if ally.climb else 30
    # Start on the L27 landing. Go 5 ft to the well, climb, then step
    # 5 ft onto the floor of L28 before offering care.
    distance = 10 + climb + (ally.speed // 2 if prone else 0)
    wins = []
    if ally.word:
        wins.append((distance, 2))
    if ally.lay:
        wins.append((distance + horizontal, 2))
    if ally.touch:
        wins.append((distance + horizontal, 1 + int(ally.swift)))
    return min(
        1 + max(0, (length - budget * ally.speed + 2 * ally.speed - 1) // (2 * ally.speed))
        for length, budget in wins
    )


def partner(people, leader, habits, offsets):
    require(habits in ("common", "rehearsed", "familiar"), "unknown briefing")
    candidates = [a for a in people if a.seat != leader and a.conscious and a.aid()]
    if not candidates:
        return None

    def priority(a):
        # Same commitment to help. What differs is which features the
        # players remember to check BEFORE assigning the standby.
        if habits == "common":
            return (not a.tough, -a.hp, a.seat)
        slow = ETA(a, offsets[a.seat], prone=habits == "rehearsed")
        return (slow, not a.tough, not a.word, -a.hp, a.seat)

    return min(candidates, key=priority)


def plan(info, team, leader, helper, eta, *, confirmed, style="ordinary"):
    """A helper's first available turn is not a turn before an unseen enemy."""
    require(style in ("ordinary", "cautious", "bold"), "unknown preference")
    if not team or len(team) == 1:
        return "together"
    person = next(a for a in team if a.seat == leader)
    if style == "cautious":
        return "together"
    if info.defends:
        # Nothing here implies enemy number, statistics, sectors or order.
        # Someone must be close enough to intervene from the outset.
        return "pair" if helper and style == "bold" else "together"
    if info.hollow and style != "bold":
        return "pair" if helper else "together"
    if person.tough and person.independent and style == "bold":
        return "solo"
    if helper and confirmed and eta == 1 and person.tough:
        return "signal"
    return "pair" if helper else "together"
