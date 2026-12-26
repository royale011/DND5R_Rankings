"""Verified H3 access, actual purchase and custody. No automatic starting gold or stock."""

import json
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from strength.adventure import spire_link as link
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest

SOURCE = Path(__file__).with_name("spire_supplies.json")
KINDS = ("heal", "mana", "greater", "superior")
CAP = {"mana": 1, "greater": 3, "superior": 5}
PRICES = {"heal": 50, "mana": 50, "greater": 200, "superior": 2000}


def verify():
    pins = json.loads(SOURCE.read_bytes())
    require(len(pins) == 19, "missing vendor")
    for p, h in pins.items():
        require(digest(read(*p.split("#"))) == h, "store rules changed")
    return digest(pins)


@dataclass(frozen=True)
class Progress:
    ebon: bool = False
    damned: bool = False
    guardians: bool = False
    marrowgar: bool = False
    deathwhisper: bool = False
    returned: bool = False

    @property
    def score(self):
        require(
            all(type(t) is bool for t in vars(self).values()), "missing prior evidence"
        )
        # H3 uses Ashen Verdict, not the separate initial 40 and 10 awards.
        return (
            3
            + self.ebon
            + self.damned
            + self.guardians
            + 2 * (self.marrowgar + self.deathwhisper)
            + self.returned
        )


def price(kind, renown):
    require(kind in KINDS and type(renown) is int and 0 <= renown, "bad shelf")
    cut = (
        25
        if renown >= 50
        else 15
        if renown >= 25
        else 10
        if renown >= 10 and kind != "superior"
        else 0
    )
    return PRICES[kind] * (100 - cut)  # copper


@dataclass(frozen=True)
class Visit:
    # Accepted time outside combat, including a known meeting and exchange.
    # It is not the time spent on a round of active combat.
    elapsed: int
    exchange: int
    at_store: bool
    returned: bool

    def arrival(self):
        require(
            type(self.elapsed) is type(self.exchange) is int
            and self.elapsed >= 0
            and self.exchange > 0
            and self.at_store is self.returned is True,
            "unconfirmed return",
        )
        return self.elapsed + self.exchange


def shuttle_time(
    *,
    entrance_active,
    at_rampart,
    rampart_active,
    back_at_house,
    back_on_site,
    travel,
    trade,
):
    # The courier personally activated H1 on an earlier visit and stands on
    # L6. Buying and the two walks are separate. No presets for the chapter.
    require(
        all(
            type(t) is bool
            for t in (
                entrance_active,
                at_rampart,
                rampart_active,
                back_at_house,
                back_on_site,
            )
        )
        and type(travel) is int
        and travel > 0
        and type(trade) is int
        and trade > 0,
        "missing walking/trading record",
    )
    if not (entrance_active and at_rampart and back_at_house and back_on_site):
        return None
    return Visit(
        travel + 6 * (2 + int(not rampart_active)), trade, True, True
    ).arrival()


def member(who):
    require(type(who) is int and who in link.SEATS, "other party")


@dataclass(frozen=True)
class Stock:
    coins: int
    shelf: tuple[int, ...]
    clock: int
    # Zero-based serial within each item. Never count a transferred vial twice.
    paid: tuple = ()

    def __post_init__(self):
        require(
            type(self.clock) is type(self.coins) is int
            and self.coins >= 0
            and self.clock >= 0
            and type(self.shelf) is tuple
            and len(self.shelf) == 4
            and all(type(n) is int and n >= 0 for n in self.shelf)
            and type(self.paid) is tuple,
            "unpriced opening",
        )
        for q in self.paid:
            require(
                type(q) is tuple
                and len(q) == 3
                and q[0] in KINDS
                and type(q[2]) is int
                and q[2] > 0,
                "invalid vial",
            )
            if q[1] is not None:
                member(q[1])

    def purchase(self, who, wish, progress, visit):
        member(who)
        require(
            type(progress) is Progress
            and type(visit) is Visit
            and type(wish) is tuple
            and wish,
            "unverified purchase",
        )
        when = visit.arrival()
        require(when >= self.clock, "earlier delivery")
        left = list(self.shelf)
        coins = self.coins
        paid = list(self.paid)
        for name in wish:
            cost = price(name, progress.score)
            slot = KINDS.index(name)
            if cost <= coins and left[slot]:
                left[slot] -= 1
                coins -= cost
                paid.append((name, who, cost))
        return Stock(coins, tuple(left), when, tuple(paid))

    def handoff(self, index, actor, to, *, at, verified):
        member(actor)
        if to is not None:
            member(to)
        require(
            type(at) is int
            and at >= self.clock
            and verified is True
            and type(index) is int
            and 0 <= index < len(self.paid)
            and actor != to,
            "missing interaction",
        )
        name, holder, cost = self.paid[index]
        require(holder == actor, "not held")
        return replace(
            self,
            clock=at,
            paid=self.paid[:index] + ((name, to, cost),) + self.paid[index + 1 :],
        )

    def healing(self, index, actor, *, at, gap, touch, bonus):
        from strength.adventure.frost_response import blocked

        require(
            touch is True and bonus is True, "unreachable patient or spent bonus action"
        )
        after = self.handoff(index, actor, None, at=at, verified=True)
        require(self.paid[index][0] == "heal", "not a healing potion")
        # A consumed bottle inside Life Suppression stays spent.
        return after, not blocked(gap)

    def mana(self, index, actor, *, at, before, full, rank, pact, bonus):
        require(
            bonus is True
            and type(pact) is bool
            and type(before) is type(full) is link.Stock
            and type(rank) is int,
            "unverified pool",
        )
        after = self.handoff(index, actor, None, at=at, verified=True)
        item = self.paid[index][0]
        require(
            item in CAP
            and 1 <= rank <= CAP[item]
            and full.maximum == before.maximum
            and before.pact <= full.pact
            and all(
                before.slots.count(n) <= full.slots.count(n) for n in set(before.slots)
            )
            and (before.door, before.eye, before.sight)
            == (full.door, full.eye, full.sight),
            "wrong spell resource",
        )
        # Only the verified pools used by the transport ledger are represented.
        if pact:
            require(
                rank == 5 and before.pact < full.pact, "no spent eligible pact slot"
            )
            now = replace(before, pact=before.pact + 1)
        else:
            require(
                3 <= rank and before.slots.count(rank) < full.slots.count(rank),
                "no paid high-level slot",
            )
            now = replace(before, slots=tuple(sorted((*before.slots, rank))))
        return after, now


def prices():
    for ebon, delivered in product((False, True), repeat=2):
        p = Progress(ebon, True, True, True, True, delivered)
        for start in (0, 45, 50, 135, 180, 200, 2000):
            for available in (0, 1, 4):
                basket = Stock(start * 100, (available, 0, 0, 1), 0)
                sale = basket.purchase(0, ("heal",) * 4, p, Visit(0, 60, True, True))
                yield {
                    "ebon": ebon,
                    "aliveAtBase": delivered,
                    "renown": p.score,
                    "offered": available,
                    "budgetGP": start,
                    "costCP": price("heal", p.score),
                    "count": len(sale.paid),
                    "remainingCP": sale.coins,
                    "superiorCP": price("superior", p.score),
                    "rankEligible": False,
                }
