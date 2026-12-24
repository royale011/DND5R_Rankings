"""Check ceiling effects and isolate differences without making hybrid characters eligible."""

from collections import Counter
from fractions import Fraction

from . import museum_attic as native
from . import museum_flight as flight
from . import museum_outfit as gear
from .chain_catalog import require
from .museum_panel import RUNS


def exact(role, rounds=42, limit=None, adv=False):
    # Unopposed private work only. Nine other rounds include retrieving
    # both items, travel, inspection, the climb, and propping the window.
    chances = []
    for dc, mod, both in [
        (10, role["sleight"], False),
        (13, role["acrobatics"], False),
        (14, role["dex"] + 2 * int(role["tools"]), adv and role["tools"]),
        (12, role["athletics"], False),
    ]:
        f = Fraction(sum(d + mod < dc for d in range(1, 21)), 20)
        chances.append(1 - f ** (1 + int(both)))
    dist = [Fraction(1)] + [Fraction()] * rounds
    for p in chances:
        new = [Fraction() for _ in dist]
        for j, val in enumerate(dist):
            if not val:
                continue
            for k in range(j + 1, min(rounds, j + (limit or rounds)) + 1):
                new[k] += p * val
                val *= 1 - p
        dist = new
    return sum(dist), sum(Fraction(1, p) for p in chances)


def ceiling(cards):
    for name in sorted(cards):
        for bound, adv in ((None, False), (3, False), (10, False), (None, True)):
            ok, avg = exact(cards[name], limit=bound, adv=adv)
            yield dict(
                role=name,
                attempts=bound or "clock",
                advantage=adv,
                openPct=round(100 * float(ok), 7),
                missPer1024=round(1024 * float(1 - ok), 6),
                expectedSeconds=round(6 * (9 + float(avg)), 2),
                exact=str(ok),
            )


def attribution(cards):
    # Same route and same event keys. These partial replacements explain
    # the observed pair, never select a hybrid for play.
    q0 = [
        q
        for q in native.approaches()
        if q["subject"] == "Rogue" and q["team"] == "learned"
    ]
    for segment in ("all", "A", "B"):
        use = [
            q for q in q0 if segment in ("all", "A" if q["seed"] < 30000000 else "B")
        ]
        for label, changes in [
            ("base", ()),
            ("saves", ("saves",)),
            ("escape", ("escape",)),
            ("athletics", ("athletics",)),
            ("stealth", ("stealth",)),
            ("constitution", ("con", "conSave")),
            ("both", ("saves", "athletics")),
            ("all", tuple(cards["Rogue"])),
        ]:
            who = cards["Fighter"] | {k: cards["Rogue"][k] for k in changes}
            g = Counter()
            for q in use:
                for j in range(RUNS):
                    result = flight.contest(q, j, cards | {"Fighter": who}, "avoid")
                    g["n"] += 1
                    g["grabbed"] += int("take" in result["reached"])
                    g["vent"] += int("duct" in result["reached"])
                    g["street"] += int(result["stop"] == "street")
            yield dict(batch=segment, fields=label, **g)


def money(cards):
    for q in native.approaches():
        if q["seed"] != 29122310:
            continue
        for bird in (True, False) if q["team"] == "learned" else (False,):
            for move in (False, True):
                for stock in ("owned", "class", "cash"):
                    x = q | dict(rotate=move)
                    crew = gear.roster(x)
                    carrier, agent, runner = gear.roles(x, bird, cards)
                    require(len({carrier, agent, runner}) == 3, "conflicting tasks")
                    b = gear.budget(x, stock, bird)
                    yield dict(
                        subject=x["subject"],
                        team=x["team"],
                        owl=int(bird),
                        rotate=int(move),
                        stock=stock,
                        carrier=crew[carrier],
                        attic=crew[agent],
                        courier=crew[runner],
                        cashCp=b["cash"],
                        costCp=b["spent"],
                        ownKit=b["native"],
                        purchase=b["bought"],
                        hasTools=b["kit"],
                    )
