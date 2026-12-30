"""A modifier to an existing initiative check never creates a new turn."""

import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import ability_window as prior
from strength.adventure.chain_catalog import require

if __package__:
    from . import matched_arms as pair
else:
    import matched_arms as pair

SHEETS = {
    "reflex": (
        "Barbarian/Path of the Lightning Vessel/SGEHPP",
        "Lightning Vessel",
        ("dexterity",),
    ),
    "draw": ("Fighter/Gunslinger/MercerGunslinger", "Gunslinger", ("quickdraw",)),
}
FEATURES = {"reflex": ((10, "Lightning Reflexes"),), "draw": ((7, "Quickdraw"),)}
CUES = ("check", "ready", "active", "bonus", "position", "present", "first")


def legal(tag, p):
    name, short, _ = SHEETS[tag]
    require(
        p.school == short
        and p.training == ((name.split("/")[0], 13),)
        and not p.kit.origin.boost,
        "unknown skill or initiative source",
    )
    require(tag != "draw" or p.far.name == "Longbow", "not a firearm comparison")


@contextmanager
def priority(p, bonus, enabled, ledger):
    ledger.update(check=1, ready=int(bool(p.hp)))
    before = p.init
    if enabled:
        p.init += bonus
        ledger.update(active=1, bonus=bonus)
    try:
        yield
    finally:
        p.init = before


def place(order, seat, ledger):
    require(order.count(seat) <= 1, "extra action")
    if seat in order:
        ledger.update(
            position=order.index(seat) + 1, present=1, first=int(order[0] == seat)
        )


@contextmanager
def apply(tag, seat, option):
    require(option in ("off", *SHEETS[tag][2]), "unknown trigger")
    extra = 0
    book = defaultdict(list)

    class Rule:
        def rolls(self):
            nonlocal extra
            p = self.party[seat]
            legal(tag, p.card)
            cost = max(1, p.card.stats[2]) if tag == "reflex" else 5
            if extra:
                require(extra == cost, "changed trait")
            extra = cost
            result = Counter()
            book[getattr(self, "area_key", None) or self.site].append(result)
            with priority(p, extra, option != "off", result):
                answer = super().rolls()
            order = [i[2] if isinstance(i, tuple) else i for i in self.order]
            if getattr(self, "area_key", None) == "trail":
                order = list(self.queue)
            place(order, seat, result)
            return answer

    class Outside(Rule, prior.mission.play.talk.Mind):
        area_key = "trail"

    class Inside(Rule, prior.mission.FIRST.Delivery):
        area_key = "station"

    class Fight(Rule, prior.battle.Clash):
        pass

    class Exit(prior.giant.FinalRoom):
        def turn_order(self):
            require(
                extra and self.condition in ("same", "fast"), "not original initiative"
            )
            p = self.party[seat]
            result = Counter()
            book["exit-" + self.condition].append(result)
            with priority(p, extra, option != "off", result):
                order = super().turn_order()
            place(order, seat, result)
            return order

    with (
        patch.object(prior.mission.play.talk, "Mind", Outside),
        patch.object(prior.mission.FIRST, "Delivery", Inside),
        patch.object(prior.battle, "Clash", Fight),
        patch.object(prior.giant, "FinalRoom", Exit),
    ):
        yield book


if __name__ == "__main__":
    pair.main(sys.modules[__name__], sys.argv[1:])
