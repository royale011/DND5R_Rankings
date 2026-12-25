"""Repeat only the fort random inputs, before inspecting which side delivers."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import intervention_trials as replay
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import tracked_day as route
else:
    import tracked_day as route

play, pilot, day = route.play, route.pilot, route.day
N = replay.STEPS[-1]


def pairs(rows):
    old = {}
    for ix, h, policy, entries in rows:
        for g, spent, data in entries:
            if policy == "base":
                old[ix, h, g] = (spent, data)
                continue
            evidence = dict(zip(route.probe.KEYS, spent, strict=True))
            if evidence.get(policy, 0):
                yield [ix, h, g, policy], old[ix, h, g], (spent, data)
            else:
                require(data == old[ix, h, g][1], "different day without activation")


def execute(cfg, j, query, before, after):
    ix, h, g, policy = query
    deck, opt, panels, cost = cfg
    key, hands = deck[ix]
    seed = pilot.draws()[j][0]
    team, slot, bags = pilot.assign(pilot.draws()[j], opt)
    team[slot], _, bags[slot] = hands[h]
    require(pilot.choice(hands, seed, slot) == h, "unmatched seat")
    plan = pilot.forge.kits.provision(tuple(bags))
    args = (tuple(team), slot, seed, g, key, cost, panels[g], plan, "respond")
    old = play.play.field

    def half(label, prior):
        expected, data = prior
        if not day.assess(*data[:2], slot)["arrived"]:
            return [], None, []
        log = []

        def engage(*a, **kw):
            with route.probe.update(slot, key[0], label, log):
                return old(*a, **kw)

        rows = []
        checks = []
        at = None
        with patch.object(play.play, "field", engage), pilot.supply.charges():
            for n in range(N):
                log.clear()
                value, start, dice = replay.test_round(
                    args, (ix, h, g, slot, label, False), None, data[:2], n, False
                )
                if at is None:
                    at = start
                require(
                    at == start
                    and log
                    and all([d[k] for k in route.probe.KEYS] == expected for d in log)
                    and (n or digest(value) == digest(data)),
                    "altered approach",
                )
                rows.append(value)
                checks.append(dice)
        return rows, at, checks

    a = half("base", before)
    b = half(policy, after)
    common = []
    for x, y in zip(a[2], b[2]):
        shared = sorted(x.keys() & y.keys())
        require(shared and all(x[k] == y[k] for k in shared), "shifted dice")
        common.append([len(shared), digest([[k, x[k]] for k in shared])])
    return [query, a[:2], b[:2], common]


def stamp():
    return [
        route.signature(),
        sha(Path(__file__).read_bytes()),
        sha(Path(replay.__file__).read_bytes()),
        list(replay.STEPS),
    ]


def run(src, previous, out, n):
    require(
        1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and json.loads((previous / "inputs.txt").read_bytes()) == route.signature(),
        "wrong conditions",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(previous),
                str(out),
                str(n),
                str(i),
            ],
            timeout=3250,
        )
        for i in range(n)
    ]
    failures = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out:
            failures.append(x.stderr.decode()[-1066:])
            if len(failures) == 1:
                print(failures[0], flush=True)
    require(not failures and len(list(out.glob("*.json"))) == 572, str(failures[:1]))


if __name__ == "__main__":
    src, previous, out = map(Path, sys.argv[1:4])
    n = int(sys.argv[4])
    if len(sys.argv) == 5:
        run(src, previous, out, n)
    else:
        _, cfg = pilot.supply.deck(src)
        for j in range(int(sys.argv[5]), 572, n):
            seed, slot, earlier = json.loads((previous / f"{j}.json").read_bytes())
            results = [execute(cfg, j, *job) for job in pairs(earlier)]
            (out / f"{j}.json").write_bytes(encode([seed, slot, results]))
