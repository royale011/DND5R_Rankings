"""Reconstruct a physical reserve's own journey with the same team and map."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import opening_pilot as pilot
from strength.adventure import stages_report as day
from strength.adventure import watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.intervention_trials import STEPS
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

SITE = day.play.FIRST.Delivery


def trial(args):
    original = SITE.attach
    key = SITE.address
    stamps = []

    def track(g, *a, **kw):
        original(g, *a, **kw)
        stamps.append(
            digest(
                [
                    g.committed.elapsed,
                    g.keeper,
                    sorted(g.patrol.values()),
                    g.owner_scroll,
                    list(g.goods.bottles),
                    [watch_carry.ledger(p) for p in g.party[:4]],
                ]
            )
        )

    def shift(room, action):
        x = key(room, action)
        require(x.startswith("fort/"), "changed opening")
        return x if not repeat else x + "/station-repeat/" + str(repeat)

    values = []
    with (
        patch.object(SITE, "attach", track),
        patch.object(SITE, "address", shift),
        pilot.supply.charges(),
    ):
        for repeat in range(STEPS[-1]):
            stamps.clear()
            raw = day.play.trial(args, "prior")
            facts = day.assess(raw[0], raw[1], args[1])
            if not facts["arrived"]:
                require(not stamps and not repeat, "lost reserve")
                return [None, [raw]]
            require(stamps and len(set(stamps)) == 1, "missing prior")
            if not repeat:
                pin = stamps[0]
            require(
                stamps[0] == pin and (not values or raw[0] == values[0][0]), "new start"
            )
            values.append(raw)
    return [pin, values]


def one(cfg, j):
    deck, opt, panels, cost = cfg
    key, hands = deck[0]
    require(
        key[0] == "Ref" and len(hands) == 1 and hands[0][1] == 10**12,
        "other comparison",
    )
    c = pilot.draws()[j]
    team, slot, bags = pilot.assign(c, opt)
    team[slot], _, bags[slot] = hands[0]
    pack = pilot.forge.kits.provision(tuple(bags))
    return [
        c[0],
        slot,
        pilot.pack_info(pack),
        [
            [
                g,
                *trial(
                    (tuple(team), slot, c[0], g, key, cost, panels[g], pack, "respond")
                ),
            ]
            for g in day.play.MODES
        ],
    ]


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        day.metadata(),
        list(STEPS),
        sha(Path(pilot.__file__).read_bytes()),
    ]


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=1800,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-820:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.error or x.timed_out
        ]
        require(not errors, str(errors[:1]))
    else:
        _, cfg = pilot.supply.deck(src)
        for j in range(int(sys.argv[4]), 572, n):
            (out / f"{j}.json").write_bytes(encode(one(cfg, j)))
