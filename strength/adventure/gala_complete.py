"""Re-evaluate ALL starts at the first wall approach or an earlier interruption.
The V13-specific staff exception applies even to secret doors."""

import sys
from dataclasses import replace
from pathlib import Path

from . import gala_armor as ward
from . import gemstone_batch as gem
from . import gemstone_room as room
from . import gemstone_service as service
from . import museum_floor as floor
from .chain_catalog import read, require
from .validation import digest


def authority():
    path = "/adventureData/0/data/1/entries/7/entries/2/entries/14"
    source = "adventure/adventure-kftgv.json"
    trap = read(source, path + "/entries/4")
    require(
        trap["id"] == "067"
        and "don't prevent the curator or the museum guards from opening the doors"
        in trap["entries"][1]
        and "including secret doors" in trap["entries"][1],
        "recheck staff access",
    )
    return digest(read(source, path))


def opening(key, q, s, cards):
    seed, n, _mode, _plan = key
    # Do not wait to see whether the runner will succeed at the wall.
    # Stop the old trace immediately after the first paid move.
    pilot = floor.Party(seed, "three", "three", False, 7506, {"three": cards["Ranger"]})
    first = floor.wins(cards["Ranger"], pilot, n, "wing")
    for i, e in enumerate(s["events"]):
        if e[1] == "move" and type(e[2]) is int:
            require(e[0] == 7512 and e[2] == 0 and e[3] in (4, 5), "wrong approach")
            prefix = s["events"][: i + 1]
            return {
                "events": prefix,
                "index": e[3],
                "at": e[0],
                "attempts": sum(z[1] == "scale" for z in prefix),
                "hasEgg": True,
                "stop": "at-wall",
                "runnerFirst": first,
            }
    require(
        s["stop"]
        in (
            "held-at-door",
            "caught-again",
            "held-with-egg",
            "double-hold",
            "caught-leaving",
        ),
        "unknown pre-wall stop",
    )
    return s | {"runnerFirst": first}


def route(key, q, s, role, cards, permission="pass", *, leather=False):
    seed, n, mode, plan = key
    alt = mode == "alternating"
    require(not leather or role != "ward", "two AC formulas")
    ac = 15 if leather else 16 if role == "ward" else 13
    h = room.resume(seed, n, alt, plan, s, replace(room.PLANS[permission], ac=ac))
    v = r = None
    if h["stop"] == "through":
        adjusted = cards | {"Ranger": cards["Ranger"] | {"hp": h["hp"]}}
        v = gem.hall.run(
            seed,
            n,
            alt,
            h,
            plan,
            adjusted,
            replace(gem.rules.VARIANTS["relief"], ac=ac),
        )
        if v["reached"]:
            r = gem.street.chase(
                seed, n, alt, plan, v, cards["Ranger"], gem.sight.RULES["follow"]
            )
            r = gem.edge.project(key, v, r, gem.sight.RULES["follow"], "paid")
    packet = gem.request(q, n, alt, plan, cards, ward.SEATS[role], h, v, r, permission)
    if role == "ward":
        packet["expedition"]["ward"] = {
            "target": "three",
            "consents": True,
            "noArmor": True,
            "lead": 600,
            "duration": 28800,
            "source": ward.SPELL,
        }
    if leather:
        packet["expedition"]["stash"] = True
    return h, v, r, packet


def groups(cards):
    authority()
    for key, q, s in ward.starts(cards):
        at = opening(key, q, s, cards)
        for role in ward.SEATS:
            yield key, role, at, route(key, q, at, role, cards)


def run(root, workers):
    gem.earlier.prepare(root, workers)
    jobs = {}
    for key, role, s, values in groups(gem.earlier.party()):
        q = values[-1]
        jobs.setdefault(ward.group(key, role, q), []).append(q)
    for name, qs in jobs.items():
        plan = name.split("-")[-1]
        yes = "service" in name
        if name.startswith("ward"):
            code = ward.build(root, plan, yes)
            driver = ward.driver(plan, yes)
        else:
            code = (service.code if yes else gem.build)(root, plan)
            driver = (service.driver if yes else gem.driver)(plan)
        gem.gate.receipt.execute(root, workers, code, name, driver, qs)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
