"""Repeat the final confrontation for every actual arrival, with no outcome screen."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import intervention_trials, watch_carry
from strength.adventure import remaining_party as roles
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

STEPS = intervention_trials.STEPS
SITE = roles.engine.FIRST.Delivery


def stamp():
    return [sha(Path(__file__).read_bytes()), roles.stamp(), list(STEPS)]


def series(args, record):
    attach = SITE.attach
    address = SITE.address
    notes = []

    def tag(game, event):
        x = address(game, event)
        require(x.startswith("fort/"), "not the station")
        return x if not rep else f"{x}/station-repeat/{rep}"

    def watch(g, *a, **kw):
        attach(g, *a, **kw)
        notes.append(
            digest(
                [
                    g.committed.elapsed,
                    g.keeper,
                    g.owner_scroll,
                    [watch_carry.ledger(p) for p in g.party[:4]],
                    sorted(g.patrol.values()),
                    list(g.goods.bottles),
                ]
            )
        )

    observations = []
    with patch.object(SITE, "address", tag), patch.object(SITE, "attach", watch):
        for rep in range(STEPS[-1]):
            notes.clear()
            event = roles.engine.trial(args, "prior")
            require(
                notes
                and len(set(notes)) == 1
                and event[0] == record[4]
                and (rep or encode(event[1]) == encode(record[5])),
                "changed opening",
            )
            if rep == 0:
                before = notes[0]
            require(notes[0] == before, "different entrance")
            stats = roles.day.assess(event[0], event[1], args[1])
            require(
                stats["arrived"] and bool(stats["finish"]) == bool(event[3]),
                "unobserved delivery",
            )
            observations.append([before, event[1], event[3], event[4]])
    return [*record[:3], observations]


def collect(src, out, n, i):
    data = roles.engine.play.led
    cards, _, cfg = data.prepare(src)
    pool = data.bundles(cards)
    heroes, opt, boards, cost = cfg
    for j, case, needs in roles.inputs():
        if j % n != i:
            continue
        seed = case[0]
        team, slot = roles.engine.play.base.groups.crew(case, opt)
        poses = list(data.assigned(case, pool))
        rows = []
        for item in needs:
            if item[8] is None:
                continue
            ix, h, g = item[:3]
            key, k, supply = poses[ix]
            require(h == k, "other loadout")
            team[slot] = heroes[key][h][0]
            args = tuple(team), slot, seed, g, key, cost, boards[g], supply, "respond"
            try:
                rows.append(series(args, item))
            except Exception as e:
                raise ValueError((seed, ix, h, g)) from e
        (out / f"{j}.json").write_bytes(encode([seed, rows]))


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
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1230:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        collect(src, out, n, int(sys.argv[4]))
