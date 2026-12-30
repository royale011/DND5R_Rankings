"""Separate who can be assigned from the party optimum after seeing a result."""

from fractions import Fraction

from . import artwing_batch as batch
from . import museum_outfit as kit
from . import night_rope
from .chain_catalog import require


def schedule(person):
    # Same ordinary kit. One test per six seconds, fixed work costs 9 rounds
    # before opening and 6 rounds to set and drop the actual three lengths.
    knot = Fraction(11 + person["sleight"], 20)
    checks = [
        knot,
        Fraction(8 + person["acrobatics"], 20),
        Fraction(7 + person["dex"] + 2 * int(person["tools"]), 20),
        Fraction(9 + person["athletics"], 20),
        knot,
        knot,
        knot,
    ]
    dist = [Fraction(1)] + [Fraction(0)] * len(checks)
    for _ in range(51 - 9 - 6):
        nxt = [Fraction(0)] * len(dist)
        for k, probability in enumerate(checks):
            nxt[k + 1] += probability * dist[k]
            nxt[k] += (1 - probability) * dist[k]
        nxt[-1] += dist[-1]
        dist = nxt
    require(sum(dist) == 1, "lost mass")
    return dist[-1], 6 * (15 + sum(1 / p for p in checks))


def actual():
    cards = batch.parent.prior.full.gem.earlier.party()
    table = []
    for i in batch.parent.prior.full.gem.gate.seat.candidates():
        q = i | {"subject": "Ref"}
        require(
            kit.roles(q, False, cards) == ("three", "examined", "two")
            and kit.roster(q)["one"] == "Bard",
            "unavailable guide",
        )
        for n in range(128):
            strategies = {}
            for who in ("Ref", "Bard"):
                # Borrow only the second helper's documented actions. Check
                # the same actor and repurchase with original party resources.
                scenario = q if who == "Ref" else q | {"subject": "Wizard"}
                prep = kit.prepare(scenario, n, cards)
                require(
                    kit.roster(q)[prep["agent"]] == who
                    and prep["runner"] == "three"
                    and prep["street"] == "two",
                    "pasted role",
                )
                original = kit.budget(q)
                require(
                    original["cash"] == 3500
                    and original == prep["resources"] | {"cash": 3500},
                    "pasted money",
                )
                prep["resources"] = original
                line = night_rope.rope(q, n, cards, prep)
                require(
                    line["paid"] == 300
                    and line["balance"] == 500
                    and line["spans"] == 3
                    and line["length"] - line["allowance"] == 45,
                    "different material",
                )
                strategies[who] = line["at"]
            table.append(
                {
                    "seed": q["seed"],
                    "repeat": n,
                    "ref": strategies["Ref"],
                    "bard": strategies["Bard"],
                }
            )
    require(len(table) == 1024, "changed exposure")
    return table
