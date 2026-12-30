"""Short matched end-to-end checks, not a throughput forecast."""

import gzip
import json
import sys
from collections import Counter
from contextlib import nullcontext
from itertools import permutations
from pathlib import Path
from time import perf_counter_ns as now
from unittest.mock import patch

from strength.adventure import choice_giant, exit_masks, roles_flight
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from decisions import Field, meeting, old, proof, visible
from single import SPOTS
from witness import read


def execute(c, key, team, seat, cost, maps, mode, shipment, arm):
    forms = [""] * 4
    forms[seat] = old.ledger.roles_loadout.choose(key[0], team[seat])
    hero = team[seat]
    prefer = hero.far and hero.far.name in old.draw.firing.FOCUS

    class Direct(Field):
        def arrange(self):
            order = roles_flight.Departure.arrange(self)
            t = now()
            if arm == "field":
                v, _ = visible(self, order, shipment)
                self.condition = "fast" if v["reason"] == "switch" else "same"
            else:
                meeting(self, shipment)
                self.condition = arm
            self.compute = now() - t
            with patch.object(roles_flight.Departure, "arrange", lambda h: order):
                return super().arrange()

    with (
        old.draw.firing.stop_short(seat, hero, Counter()) if prefer else nullcontext(),
        old.ledger.crew.configure(key, hero, forms, seat, "live", Counter()),
        old.base.kits.travel(shipment),
        old.base.tr.policy("area", c[0], Counter()),
    ):
        g = Direct(team, cost, mode, c[0], maps[mode], seat, "ordinary")
        g.ledger = []
        g.observed = None
        g.compute = 0
        state = Counter()
        if not g.enter() and g.steps["mouth"]:
            g.restart(state)
        g.ledger.clear()
        t = now()
        z = dict(zip(choice_giant.METRICS, choice_giant.finish(g), strict=True))
        after = now() - t
        seen = exit_masks.census(g, z)
        return (
            [
                g.condition,
                g.observed,
                g.ledger,
                g.tick,
                seen,
                [
                    z[k]
                    for k in (
                        "acquired",
                        "pieceOut",
                        "delivered",
                        "crossed",
                        "dead",
                        "totalSlots",
                    )
                ],
            ],
            after,
            g.compute,
        )


def validate(roles, folder, out):
    start = now()
    deck, inv, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    maps, geo = choice_giant.verify_geometry()
    require(not geo["quarantined"], "geometry")
    lookup = old.ledger.bundles(deck)
    trial = old.draw.fresh()
    order = tuple(permutations(("same", "fast", "field")))
    setup = now() - start
    events = []
    for no, j in enumerate(SPOTS):
        group = folder / ("priceMainA" if j < 286 else "priceMainB")
        meta = read(group / "done.json")
        prior = json.loads(gzip.decompress((group / f"{j}.gz").read_bytes()))
        require(
            digest(prior) == dict(meta["receipts"])[j] and meta["protocol"] == proof(),
            "reference",
        )
        for policy in order[no % 6]:
            begin = now()
            team, seat = old.base.groups.crew(trial[j], opt)
            suffix = 0
            decisions = 0
            answers = []
            for i, (k, num, gear) in enumerate(old.ledger.assigned(trial[j], lookup)):
                team[seat] = heroes[k][num][0]
                for mode in old.base.tr.MODES:
                    outcome, tail, extra = execute(
                        trial[j], k, tuple(team), seat, cost, maps, mode, gear, policy
                    )
                    suffix += tail
                    decisions += extra
                    answers.append([i, mode, num, outcome])
            elapsed = now() - begin
            stamp = digest(answers)
            for (i, mode, num, solution), line in zip(answers, prior[2], strict=True):
                require([i, mode, num] == line[:3], "same role")
                v, states = line[-2:]
                choice = (
                    (
                        ("fast" if v["reason"] == "switch" else "same")
                        if policy == "field"
                        else policy
                    )
                    if v
                    else "same"
                )
                x = states[choice]
                require(
                    solution
                    == [
                        choice,
                        x[2],
                        x[3],
                        x[4],
                        x[1],
                        [x[0][p] for p in (1, 2, 4, 5, 6, 16)],
                    ],
                    "different run",
                )
            events.append([j, policy, elapsed, suffix, decisions, now() - begin, stamp])
    report = dict(
        eligible=False,
        rows=events,
        setupNS=setup,
        totalNS=now() - start,
        fields=[
            "index",
            "policy",
            "executionNS",
            "fromEngineNS",
            "decisionNS",
            "checkedNS",
            "digest",
        ],
    )
    with out.open("xb") as f:
        f.write(encode(report))
    print(
        {
            s: [sum(x[k] for x in events if x[1] == s) for k in range(2, 6)]
            for s in order[0]
        }
    )


if __name__ == "__main__":
    validate(*(Path(s) for s in sys.argv[1:]))
