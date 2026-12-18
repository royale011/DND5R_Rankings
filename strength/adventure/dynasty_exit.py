"""Conditional physical alternatives at Y1. No assumed tunnel, wall or automatic completion."""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations_with_replacement
from math import ceil

from .chain_catalog import require
from .social_actions import flags


@dataclass(frozen=True)
class Route:
    form: str
    depth: int
    observed: bool = True
    clear_exit: bool = True
    stable: bool = True
    equipped: bool = True
    willing: bool = True
    handover: bool = False
    concentration: bool = True
    dry: bool = True

    def __post_init__(self):
        require(self.form in ("unknown", "gap", "section", "stone", "single-object"), "unknown obstacle")
        require(type(self.depth) is int and self.depth > 0, "invalid route length")
        flags(
            self.observed,
            self.clear_exit,
            self.stable,
            self.equipped,
            self.willing,
            self.handover,
            self.concentration,
            self.dry,
        )


@dataclass(frozen=True)
class Transport:
    method: str
    slots: tuple
    loads: tuple
    rounds: int
    intervention: bool = False


def batch_plan(slots, n=5, *, split):
    """Bounded by party size. With two or more waves the caster travels last."""
    require(type(n) is int and 1 <= n <= 5 and all(type(x) is int and x >= 0 for x in slots), "invalid load")
    levels = [j for j, count in enumerate(slots, 1) if 3 <= j <= 7 and count]
    for casts in range(1, (n if split else 1) + 1):
        # Earlier/smaller slots first, no subtractions from future inventories.
        for paid in combinations_with_replacement(levels, casts):
            if any(paid.count(l) > slots[l - 1] for l in set(paid)) or sum(l - 2 for l in paid) < n:
                continue
            loads = []
            remaining = n
            for j, level in enumerate(paid):
                count = min(level - 2, remaining - (casts - j - 1))
                loads.append(count)
                remaining -= count
            require(not remaining and all(loads), "missing passenger")
            return paid, tuple(loads)
    return None


def evacuate(route, inventory):
    """One demonstrated solution for each independent, externally specified obstacle."""
    known, slots, divine = inventory
    if not route.observed or not route.clear_exit or not route.stable or not route.willing:
        return None
    if route.form == "gap":
        if not (route.concentration and route.equipped and route.dry and "Gaseous Form" in known):
            return None
        plan = batch_plan(slots, split=route.handover)
        if not plan:
            return None
        paid, loads = plan
        # One action then move cautiously at 10 ft/turn. Leave an entire
        # turn between waves for the previous party to signal arrival.
        move = ceil(route.depth / 10)
        if move >= 600:
            return None
        return Transport("Gaseous Form", paid, loads, len(paid) * (1 + move) + len(paid) - 1)
    option = {
        "section": ("Stone Shape", 4, 5),
        "stone": ("Passwall", 5, 20),
        "single-object": ("Disintegrate", 6, 10),
    }.get(route.form)
    if option is None:
        return None
    spell, rank, reach = option
    if route.depth > reach:
        return None
    if spell in known and route.equipped:
        paid = next((i for i, s in enumerate(slots, 1) if i >= rank and s), None)
        if paid is not None:
            return Transport(spell, (paid,), (5,), 1 + ceil(route.depth / 5))
    if divine and spell == "Stone Shape":
        return Transport(spell, (), (5,), 1 + ceil(route.depth / 5), True)
    return None


def consume(inventory, attempt):
    known, slots, divine = inventory
    require(sum(attempt.loads) == 5 and all(n > 0 for n in attempt.loads), "party split")
    if attempt.intervention:
        require(attempt.method == "Stone Shape" and not attempt.slots, "wrong blessing")
    else:
        require(attempt.method in known and len(attempt.slots) == len(attempt.loads), "not prepared")
        for lv, n in zip(attempt.slots, attempt.loads, strict=True):
            require(
                lv
                >= (
                    {"Stone Shape": 4, "Passwall": 5, "Disintegrate": 6, "Gaseous Form": 2 + n}.get(
                        attempt.method, 100
                    )
                ),
                "invalid payment",
            )
    require(not attempt.intervention or divine, "intervention already spent")
    left = list(slots)
    for level in attempt.slots:
        require(1 <= level <= len(left) and left[level - 1] > 0, "missing slot")
        left[level - 1] -= 1
    return known, tuple(left), divine and not attempt.intervention


def deliver(*, scholar_out, party_out, investigation_complete, received_payment, emperor_convinced):
    """The employer's contract and the later accusation are independent receipts."""
    flags(scholar_out, party_out, investigation_complete, received_payment, emperor_convinced)
    due = scholar_out and investigation_complete
    require(not received_payment or due, "unsupported reward")
    return {
        "scholar": scholar_out,
        "all": scholar_out and party_out,
        "contract": due,
        "paid": received_payment,
        "audience": emperor_convinced,
    }


def alternatives(seat):
    inventory = seat.escape
    gap = Route("gap", 20, handover=True)
    one = evacuate(Route("gap", 20), inventory)
    many = evacuate(gap, inventory)
    # One fewer highest-level slot, never an assumed free rest after the fight.
    known, slots, di = inventory
    last = max((i for i, s in enumerate(slots) if s), default=-1)
    less = tuple(s - int(i == last) for i, s in enumerate(slots))
    partial = evacuate(gap, (known, less, di))
    if many:
        consume(inventory, many)
    shaped = evacuate(Route("section", 5), inventory)
    paid = evacuate(Route("section", 5), (known, slots, False))
    tunnel = evacuate(Route("stone", 20), inventory)
    rock = evacuate(Route("single-object", 10), inventory)
    return {
        "oneWave": F(one is not None),
        "waves": F(many is not None),
        "oneFewer": F(partial is not None),
        "casts": F(len(many.slots) if many else 0),
        "turns": F(many.rounds if many else 0),
        "shape": F(shaped is not None),
        "withoutIntervention": F(paid is not None),
        "passage": F(tunnel is not None),
        "singleObject": F(rock is not None),
    }
