"""AUD chapter 4. Printed consequences and explicit partial encounters only."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from math import ceil

from . import burden_sheets
from .chain_catalog import read, require
from .field_challenges import Check, probability
from .social_actions import flags

TRAIL = ("Yaris", "Tilda", "Ezkaar")
COURT = ("Kellen", "Merias", "Serafina")
INSIDE = ("Garth", "Letta", "Bram", "Marta")
NOR = "Fallon Nor"
MILITIA = frozenset(TRAIL + COURT + INSIDE + (NOR,))
SITES = ("S1", "S2", "S5")
DANGERS = {
    "S1": ("glabrezu-a", "glabrezu-b", "marilith-a"),
    "S2": ("rendelith",),
    "S5": ("Omina", "Garos", "marilith-b"),
}
PACE = {"fast": 400, "normal": 300, "slow": 200}
THREAT = 100


@lru_cache(None)
def gear(job):
    require(job in ("Guide", "Guard", "Ref"), "unverified load")
    sheet = burden_sheets.kit(job, 13)
    require(sheet["load100"] <= sheet["normal100"], "check encumbrance")
    inventory = {k: n for k, n, _ in sheet["items"]}
    return sheet["stats"][1] // 2 - 5, 20 * inventory.get("Arrows (20)", 0), inventory.get("Shortbow", 0) > 0


@dataclass(frozen=True)
class Shot:
    actor: str
    fired: bool
    ammo: int
    hit: F
    joined: F


def intervene(
    job, *, distance=50, spent=0, can_act=True, clear=True, hands=True, proficient=False, needs_hit=False
):
    """The opening names soldiers 50 ft away. Enemy clearance and offset are controls.

    Taking part in the combat is the printed trigger. A hit requirement is an
    alternative ruling, never a grant of a second attempt on the same action.
    """
    flags(can_act, clear, hands, proficient, needs_hit)
    dex, count, bow = gear(job)
    require(
        type(spent) is int and 0 <= spent <= count and type(distance) is int and distance > 0,
        "invalid opening",
    )
    shortbow = read("items-base.json", "/baseitem/177")
    require(shortbow["name"] == "Shortbow" and shortbow["source"] == "XPHB", "wrong weapon")
    near, far = map(int, shortbow["range"].split("/"))
    remaining = count - spent
    if not (can_act and clear and hands and bow and remaining and distance <= far):
        return Shot(job, False, remaining, F(), F())
    # Both the Abveku and Glabrezu have AC 17. No inferred martial training.
    hit = F(sum(d == 20 or (d != 1 and d + dex + 5 * proficient >= 17) for d in range(1, 21)), 20)
    if distance > near:
        hit *= hit
    return Shot(job, True, remaining - 1, hit, hit if needs_hit else F(1))


def trail(unopposed, *, joined):
    """Completed unopposed rounds. None denotes a missing combat result."""
    flags(joined)
    require(type(unopposed) is int and unopposed >= 0, "invalid round")
    if joined and unopposed == 0:
        return {"Yaris": 46, "Tilda": 46, "Ezkaar": 45}
    return {name: 0 if unopposed >= (3 if name == "Ezkaar" else 2) else None for name in TRAIL}


def crossing(pace, *, rounds, lag=0, clock="station", remaining=100):
    """Compare clocks, not encounter wins. No fictional pause in elapsed time.

    Start the separate 'no aid' clock when arriving at the occupied station.
    A clock from first contact on the trail is a sensitivity test only.
    """
    require(pace in PACE and clock in ("station", "trail"), "unknown pacing")
    require(
        all(type(v) is int and v >= 0 for v in (rounds, lag, remaining)) and remaining <= 100, "invalid clock"
    )
    walk = ceil(F(2640 * 10, PACE[pace]))
    elapsed = rounds + walk + lag
    waiting = lag if clock == "station" else elapsed
    return {
        "walk": walk,
        "elapsed": elapsed,
        "unopposed": waiting,
        "room": max(0, THREAT - waiting),
        "missed": waiting >= THREAT,
        "flyUpper": max(0, remaining - elapsed),
    }


def flight(arm, remaining, *, lost_focus=False):
    """Do not give the XMM Mage two simultaneous concentrations.

    'shared' is a project substitution (one higher-level casting). 'separate'
    requires a second independent source. Neither is a free RAW assignment.
    """
    flags(lost_focus)
    require(arm in ("last-self", "last-knight", "shared", "separate"), "unsupported Fly setup")
    require(type(remaining) is int and 0 <= remaining <= 100, "invalid duration")
    return (
        bool(remaining and arm != "last-knight" and not lost_focus),
        bool(remaining and arm != "last-self" and (arm == "separate" or not lost_focus)),
    )


def courtyard(*, unopposed, intervened):
    """Only the initial withdrawal, not a promise of survival through the siege."""
    flags(intervened)
    require(type(unopposed) is int and unopposed >= 0, "invalid delay")
    if unopposed >= THREAT:
        return {"militia": {k: 0 for k in COURT + INSIDE + (NOR,)}, "locals": 0, "attackers": "left"}
    return {
        "militia": {k: 49 for k in COURT} if intervened else {},
        "locals": None,
        "attackers": "redirected" if intervened else "attacking",
    }


@dataclass(frozen=True)
class Aftermath:
    """Reconcile the actual surviving roster, not the number once aided."""

    alive: frozenset
    dead: frozenset
    threats: frozenset
    locals_safe: int | None
    met: bool
    stone: bool
    offered: bool

    def __post_init__(self):
        flags(self.met, self.stone, self.offered)
        require(
            all(type(x) is frozenset for x in (self.alive, self.dead, self.threats))
            and self.alive | self.dead <= MILITIA
            and self.alive.isdisjoint(self.dead),
            "contradictory roster",
        )
        require(self.threats <= frozenset(t for s in SITES for t in DANGERS[s]), "unknown attacker")
        require(
            self.locals_safe is None or type(self.locals_safe) is int and 0 <= self.locals_safe <= 6,
            "unknown civilians",
        )

    def settle(self):
        # Nor won't discuss an alliance while attacks continue. If the survivors
        # are not known, never turn uncertainty into a refused offer.
        status = "pending"
        if NOR in self.dead:
            status = "lost-commander"
        elif NOR in self.alive and self.met and not self.threats:
            if self.alive - {NOR}:
                status = "allied"
            elif self.dead == MILITIA - {NOR}:
                status = "refused"
        return {
            "state": status,
            "handed": status == "allied" and self.stone and self.offered,
            "confirmed": len(self.alive),
            "unknown": len(MILITIA - self.alive - self.dead),
            "locals": self.locals_safe,
        }


def window_table():
    for pace in PACE:
        for combat in (0, 2, 3, 6, 10, 12, 13, 20, 34, 35):
            for clock in ("station", "trail"):
                yield {
                    "pace": pace,
                    "trailRounds": combat,
                    "clock": clock,
                    **crossing(pace, rounds=combat, clock=clock),
                }


def door(*, lock_open, called, demons_defeated, force):
    """S3. Private knowledge of a layout never opens a gate. Entrance is not an alliance."""
    flags(lock_open, called, demons_defeated)
    require(force is None or type(force) is int, "need the actual Strength total")
    cooperate = called and demons_defeated
    if not lock_open:
        return "locked"
    if not cooperate and (force is None or force < 25):
        return "barred"
    return "open"


def opening(seats):
    """Physical paths, no speculative reaction timing or automatic combat wins."""
    require(len(seats) == 4, "four seats")
    guide = intervene("Guide")
    # One prospective rescuer needs to cover 45 ft to get adjacent on a
    # 50 ft straight approach. Do not give Dash and an attack the same action.
    contact = tuple(s.speed * (1 + int(s.swift)) >= 45 for s in seats)
    lock = max(
        (x for s in seats if (x := s.lock()) is not None),
        key=lambda x: 40 * x.modifier + x.floor * (x.floor - 1),
        default=None,
    )
    # Strength is a straight check, not Athletics. These isolated checks do
    # not prove that getting into the room advances the objective.
    strength = max(s.strength for s in seats)
    return {
        "personalReach": F(contact[0]),
        "near": F(any(contact)),
        "guideJoins": guide.joined,
        "canAct": F(1) if any(contact) else guide.joined,
        "pick": probability(lock, 20) if lock else F(),
        "push": probability(Check(strength), 25),
    }
