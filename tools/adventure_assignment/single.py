"""Live validation: take exactly one action before opening the retained branch results."""

import gzip
import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter_ns as ns
from unittest.mock import patch

from strength.adventure import assignment_entry, choice_giant, exit_masks, roles_flight
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from compare_paths import read_policy
from decisions import Field, frozen, old, proof, visible
from witness import read

# Earliest shift in either direction and the special accounting cases,
# split across the two originally indexed halves. No new seeds.
SPOTS = (
    0,
    5,
    20,
    36,
    37,
    134,
    170,
    266,
    287,
    291,
    294,
    295,
    307,
    331,
    336,
    380,
    442,
    472,
)


def solo(c, role, team, seat, cost, maps, mode, shipment):
    forms = [""] * 4
    forms[seat] = old.ledger.roles_loadout.choose(role[0], team[seat])
    hero = team[seat]
    prefer = hero.far and hero.far.name in old.draw.firing.FOCUS

    class Direct(Field):
        def arrange(self):
            order = roles_flight.Departure.arrange(self)
            self.seen, spent = visible(self, order, shipment)
            self.stamp = frozen(self)
            self.condition = "fast" if self.seen["reason"] == "switch" else "same"
            with patch.object(roles_flight.Departure, "arrange", lambda h: order):
                return super().arrange()

    with (
        old.draw.firing.stop_short(seat, hero, Counter()) if prefer else nullcontext(),
        old.ledger.crew.configure(role, hero, forms, seat, "live", Counter()),
        old.base.kits.travel(shipment),
        old.base.tr.policy("area", c[0], Counter()),
    ):
        g = Direct(team, cost, mode, c[0], maps[mode], seat, "ordinary")
        g.ledger = []
        g.condition = "same"
        g.seen = None
        g.observed = None
        info = Counter()
        if not g.enter() and g.steps["mouth"]:
            g.restart(info)
        start = assignment_entry.entrance(g)
        g.stamp = frozen(g)
        g.ledger = []
        z = Counter(
            dict(zip(choice_giant.METRICS, choice_giant.finish(g), strict=True))
        )
        for key in (
            "assigned",
            "exchange",
            "keyHelp",
            "spentAction",
            "who",
            "holdFast",
            "droppedOnTouch",
            "heroCarry",
            "increases",
            "running",
            "personalWall",
            "gotTurn",
            "noMove",
        ):
            z[key] = g.steps[key]
        z.update(
            heroDead=int(g.party[g.hero].life.dead),
            heroOut=int(g.hero in g.out),
            stopAbove=int(g.hero not in g.out and bool(g.steps["acquired"])),
            touched=g.record["touched"],
            short=info["short"],
            wait=info["wait"],
            hoursWaited=info["hoursWaited"],
        )
        return (
            start,
            g.stamp,
            g.seen,
            g.condition,
            [
                [int(z[k]) for k in old.OUTPUT],
                exit_masks.census(g, z),
                g.observed,
                g.ledger,
                g.tick,
            ],
        )


def validate(roles, folder, output):
    start = ns()
    deck, inventory, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    positions = old.ledger.bundles(deck)
    cases = old.draw.fresh()
    maps, geo = choice_giant.verify_geometry()
    require(not geo["quarantined"], "need geometry audit")
    data = {}
    counts = Counter()
    setup = ns() - start
    before = ns()
    for j in SPOTS:
        team, seat = old.base.groups.crew(cases[j], opt)
        for i, (k, num, equipment) in enumerate(
            old.ledger.assigned(cases[j], positions)
        ):
            team[seat] = heroes[k][num][0]
            for mode in old.base.tr.MODES:
                x = solo(cases[j], k, tuple(team), seat, cost, maps, mode, equipment)
                data[j, i, mode] = (num, x)
    executed = ns() - before
    verdict = []
    for j in SPOTS:
        directory = folder / ("priceMainA" if j < 286 else "priceMainB")
        meta = read(directory / "done.json")
        k = json.loads(gzip.decompress((directory / f"{j}.gz").read_bytes()))
        require(
            digest(k) == dict(meta["receipts"])[j]
            and meta["protocol"] == proof()
            and k[0] == j
            and digest(k[1]) == digest(cases[j]),
            "not the same opening",
        )
        for i, grid, idx, root, at, pin, context, arms in k[2]:
            num, (entered, locked, v, choice, tape) = data.pop((j, i, grid))
            require(
                num == idx
                and root == entered
                and pin == locked
                and digest(v) == digest(context)
                and digest(tape) == digest(arms[choice][:5]),
                "different live result",
            )
            verify = read_policy(context)
            require(choice == ("fast" if verify == "switch" else "same"), "live policy")
            counts[verify] += 1
            verdict.append([j, i, grid, choice, pin, digest(tape)])
    require(
        not data and sum(counts.values()) == len(SPOTS) * 82, "incomplete comparison"
    )
    out = dict(
        eligible=False,
        protocol=proof(),
        assignments=counts,
        first=digest(verdict),
        seconds=[setup / 1e9, executed / 1e9, (ns() - start - setup - executed) / 1e9],
        positions=SPOTS,
    )
    with output.open("xb") as f:
        f.write(encode(out))
    print(out["first"], counts, out["seconds"])


if __name__ == "__main__":
    validate(*(Path(s) for s in sys.argv[1:]))
