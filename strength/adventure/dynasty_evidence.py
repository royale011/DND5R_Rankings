"""Ordered local opportunities in Buried Dynasty. No free passage through combat."""

from dataclasses import dataclass
from fractions import Fraction as F

from .chain_catalog import require
from .field_challenges import Check, passive, probability
from .social_actions import assign, chance, flags
from .social_evidence import Custody, dynasty, open_cabinet, release_dragon


def scrutinize(check, dc, light):
    require(light in ("bright", "dim", "blind"), "missing vision conditions")
    if light == "blind":
        return F()
    if light == "bright":
        return probability(check, dc)
    # One source of Disadvantage, even if several conditions impede sight.
    plain = probability(check._replace(advantage=False), dc)
    return plain if check.advantage else plain**2


@dataclass(frozen=True)
class Gate:
    # Local opportunity starts with a visible door emblem. None of the characters
    # has the printed answer. No one begins at the correct statue by fiat.
    illumination: str
    feet: int
    turns: int
    clue: str = "observed"
    signal: bool = False
    receiver_later: bool = False
    receiver_feet: int | None = None
    bonus_free: bool = True
    free_interaction: bool = True
    blocked: bool = False

    def __post_init__(self):
        flags(self.bonus_free, self.signal, self.receiver_later, self.free_interaction, self.blocked)
        require(
            self.illumination in ("bright", "dim", "blind")
            and self.clue in ("observed", "compare", "direct"),
            "invalid gate policy",
        )
        require(
            type(self.turns) is int and self.turns >= 1 and type(self.feet) is int and self.feet >= 0,
            "bad gate route",
        )
        require(
            self.receiver_feet is None or type(self.receiver_feet) is int and self.receiver_feet >= 0,
            "bad link",
        )


def open_gate(seats, plan):
    team = tuple(s.actor for s in seats)
    lead = assign(team, ("Perception",))[0]
    check = team[lead]["Perception"]
    # Passive detection reveals distinct motifs. DC 14 links the style if needed.
    different = plan.illumination != "blind" and any(
        passive(a["Perception"]) - (5 if plan.illumination == "dim" else 0) >= 14 for a in team
    )
    explicit = plan.clue == "direct" or (different and plan.clue == "observed")
    compare = F(1) if explicit else scrutinize(check, 14, plan.illumination)
    actions = int(not explicit) + 1
    if plan.turns < actions:
        return {
            "motifs": F(different),
            "found": F(),
            "personal": F(),
            "handoff": F(),
            "opened": F(),
            "bonus": F(),
        }
    found = compare * scrutinize(check, 18, plan.illumination)
    # The observer spends the action on Search, not Dash. No advances in the
    # correct direction until a match has actually been found.
    available = plan.turns - actions
    spare = available - int(not plan.free_interaction)
    solo = seats[lead]
    moves = 1 + available + spare
    enough = spare >= 0 and solo.speed * moves >= plan.feet
    dash = (
        plan.bonus_free and solo.swift and not enough and spare >= 0 and solo.speed * (moves + 1) >= plan.feet
    )
    alone = (enough or dash) and not plan.blocked
    # One nearby teammate can follow a short indication on their own later turn.
    # Conditional on their own free hand, unused interaction and a clear route.
    assist = False
    if plan.signal and plan.receiver_feet is not None and not plan.blocked:
        turns = available + int(plan.receiver_later)
        assist = any(
            i != lead
            and turns > 0
            and (2 * turns + int(s.swift and plan.bonus_free)) * s.speed >= plan.receiver_feet
            for i, s in enumerate(seats)
        )
    return {
        "motifs": F(different),
        "found": found,
        "personal": found * alone,
        "handoff": found * (not alone and assist),
        "opened": found * (alone or assist),
        "bonus": found * (alone and dash),
    }


@dataclass(frozen=True)
class Exhibits:
    # Physical state on the way out. None of these is a prediction about S4.
    recovered: int
    consumed: int = 0
    lost: int = 0
    scales: int = 0
    captive: bool = False
    questioned: bool = False
    delivered: bool = False
    spy: bool = True
    documents: bool = True

    def __post_init__(self):
        flags(self.captive, self.questioned, self.delivered, self.spy, self.documents)
        require(
            all(type(n) is int and n >= 0 for n in (self.recovered, self.consumed, self.lost, self.scales))
            and self.recovered <= 3
            and self.consumed + self.lost <= self.recovered,
            "invalid potion custody",
        )
        require(not self.questioned or self.captive, "no alchemist to coerce")
        require(not self.delivered or self.questioned, "no confession")

    def at_court(self):
        return Custody(
            potions=self.recovered - self.consumed - self.lost,
            scales=self.scales,
            alchemist=self.delivered,
            spy=self.spy,
            papers_retained=self.documents,
        )


def exit_checks(modifier, trials):
    """A visible stuck grate. Stop on first success and account for every failed push."""
    require(type(trials) is int and trials > 0, "no attempts")
    once = probability(Check(modifier), 12)
    miss = 1 - once
    tail = miss**trials
    return 1 - tail, (1 - tail) / once if once else F(trials)


def address(*, out, spy, party, attacked):
    flags(out, spy, party, attacked)
    if not out:
        return "inside"
    if attacked:
        return "arrest"
    return "party" if party else "spy" if spy else "arrest"


def after_gate(seats, distance):
    team = tuple(p.actor for p in seats)
    # Search for a trap, then open in the exposure control without negating it.
    # Use a robust opener chosen before knowing the trap type.
    robust = max(seats, key=lambda x: x.con_save)
    identified = chance(team, "Arcana", 18)
    injured = sum(
        open_cabinet(identified=False, disarmed=False, save=i + robust.con_save)["incapacitated_rounds"] > 0
        for i in range(1, 21)
    )
    gate = open_gate(seats, Gate("bright", distance, 1))
    delayed = open_gate(seats, Gate("bright", distance, 2))
    dim = open_gate(seats, Gate("dim", distance, 2))
    signal = open_gate(
        seats, Gate("bright", distance, 1, signal=True, receiver_later=True, receiver_feet=distance)
    )
    # Controls after reaching an accessible lock, with a real set of tools.
    tools = [s.lock() for s in seats if s.lock() is not None]
    locks = (
        probability(max(tools, key=lambda s: 40 * s.modifier + s.floor * (s.floor - 1)), 18) if tools else F()
    )
    require(release_dragon(key=True, tools=False, check=None), "mage's key")
    force = max(p.strength for p in seats)
    opened, cost = exit_checks(force, 3)
    return {
        "detected": identified,
        "pain": F(injured, 20),
        "sensorCandidates": F(int(any(x.dispel for x in seats) and any(x.invisible for x in seats))),
        "oneWay": chance(team, "Arcana", 14),
        "motifs": gate["motifs"],
        "found": gate["found"],
        "touch": gate["opened"],
        "bonus": gate["bonus"],
        "relay": signal["opened"],
        "twoTurns": delayed["opened"],
        "twoDim": dim["opened"],
        "freedWithTools": locks,
        "grateOnce": exit_checks(force, 1)[0],
        "grateThree": opened,
        "actions": cost,
        "noScale": dynasty(team, Exhibits(3).at_court())["accepted"],
        "kept": dynasty(team, Exhibits(3, scales=1).at_court())["accepted"],
        "allSpent": dynasty(team, Exhibits(3, consumed=3, scales=1).at_court())["accepted"],
        "lostPapers": dynasty(team, Exhibits(3, scales=1, documents=False).at_court())["accepted"],
        "alchemist": dynasty(
            team, Exhibits(3, scales=1, captive=True, questioned=True, delivered=True).at_court()
        )["accepted"],
    }
