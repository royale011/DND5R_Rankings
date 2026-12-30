"""Reproduce a V15 departure under stated prior access. Never substitute an earlier vent delivery."""

import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

from strength.adventure import curator_access as access
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest

tour = access.tour
HERE = Path(__file__).parent
ARMS = ("base", "skip", "ward")
CASES = ("both", "studied")


def incoming():
    for row, old, prep, choice in tour.active():
        if row["case"] == "inside" and row["plan"] == "grasp" and row["arm"] in ARMS:
            yield row, old, prep, choice


def ticket(row, old, prep, choice, n, name, menu):
    seed = int(row["seed"])
    require(
        name in CASES and choice["stall"] and choice["ground"] <= 7470, "not staged"
    )
    result = access.gate(seed, n, access.CASES[name], rounds=2, post="pedestal")
    if not result["action"]:
        return None
    pairs = result["hide"]

    def priced(p, i, turn):
        require(
            (p, i, turn) == (seed, n, 3)
            and result["opened"]
            and not result["ring"]
            and result["paid"] == 60
            and not result["tools"],
            "different approach",
        )
        return [max(v) for v in pairs], [], [30, 30], "stand"

    # The existing producer creates a fresh post-contact sequence with the
    # same 7506 handoff. Replace the access receipt before running it.
    with patch.object(tour, "attempt", priced):
        label, q, proof = tour.opportunity(
            row, old, prep, choice, n, menu, evidence=True
        )
    route = q["expedition"]["detour"]
    route.update(
        window="door-two",
        budget=[30, 30],
        key=True,
        passCard=True,
        study=name == "studied",
        map=True,
        holder=tour.fork.GUEST,
        pairs=[list(x) for x in pairs],
        post="pedestal",
    )
    require(
        not route["climb"] and q["expedition"]["path"][0][0] == 7506,
        "borrowed crossing",
    )
    return label, q, proof


def build(root, label):
    old = tour.build(root, label)
    require(old.name == access.earlier.BIND[tour.tag(label)], "unexpected control")
    source = opened(old)
    section = (HERE / "curator_steps.js.inc").read_text()
    previous = (HERE / "privy_steps.js.inc").read_text()
    prior = previous[previous.index("  let checksAtCorner=0;") :]
    change(
        source,
        "museum.mjs",
        [
            (prior, section),
            (
                "['north-turn','inner-wall'],['inner-wall','vent'],",
                "['north-turn','west-lock'],['west-lock','gallery'],",
            ),
            (
                "at(traveler)==='vent'&&able(traveler)&&rr.detour.window==='open-for-three'&&gateSteps===4",
                "at(traveler)==='west-lock'&&able(traveler)&&rr.detour.window==='door-two'&&gateSteps===3&&keyInHand()&&openedAt===7500&&clock()===openedAt+6&&rr.detour.budget[1]===30",
            ),
        ],
    )
    return seal(root / "museum-code", source)


def driver(name):
    old = tour.driver(name)
    x = old.index("  while(!p.stopped()&&take(p,guide,'prepare-exit')){}")
    y = old.index("  p.wait(x.expedition.cut);", x)
    return old[:x] + (HERE / "curator_driver.js.inc").read_text() + "\n" + old[y:]


def tag(name):
    return "curator-" + tour.tag(name)


def inputs():
    roster = tour.setups()
    for group in incoming():
        for i in range(tour.REPS):
            for profile in CASES:
                value = ticket(*group, i, profile, roster)
                yield group, i, profile, value


def run(root, n, small):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    tasks = defaultdict(dict)
    for _, _, _, value in inputs():
        if not value:
            continue
        name, packet, _ = value
        bucket = tasks[name]
        if not small or len(bucket) < 2:
            bucket[digest(packet)] = packet
    for name, rows in tasks.items():
        tour.prior.base.museum_credit.execute(
            root, n, build(root, name), tag(name), driver(name), list(rows.values())
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), len(sys.argv) > 3)
