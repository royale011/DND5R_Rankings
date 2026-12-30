"""Reopen just the recorded approach. Arrest the run before fort initiative."""

import sys
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import continuation_audit as m
from strength.adventure import station_shortfalls, watch_carry
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs


def stamp():
    return [
        m.stamp(),
        sha(Path(__file__).read_bytes()),
        sha(Path(watch_carry.__file__).read_bytes()),
    ]


def entries(x, y):
    for org, o in zip(("original", "farmer"), (x, y), strict=True):
        for style, name, _, _, pieces in o[2]:
            for grid, z, _, _, rows, _ in pieces:
                if rows:
                    require(
                        len(rows) == 8 and all(r[0] == rows[0][0] for r in rows),
                        "different approach",
                    )
                    yield [org, style, name, grid], z[0], rows


class Entered(Exception):
    pass


def halt(args, style, name):
    prior = m.AREA.attach
    start = m.BATTLE.play
    point = []
    frame = []

    def battle(g):
        v = start(g)
        point.append([v, g.tick])
        return v

    def inspect(g, game, departure, *a, **kw):
        prior(g, game, departure, *a, **kw)
        h = digest(
            [
                g.committed.elapsed,
                g.keeper,
                g.owner_scroll,
                [watch_carry.ledger(p) for p in g.party[:4]],
                sorted(g.patrol.values()),
                list(g.goods.bottles),
            ]
        )
        route = g.route_card
        act = g.committed
        require(
            len(point) == 1
            and point[0][0] == "cleared"
            and act.elapsed == route.at(act.range_ft),
            "missing paid time",
        )
        frame.append(
            [
                h,
                point[0][1],
                game.tick,
                departure.rounds,
                route.trail_turns,
                route.pace,
                route.progress,
                route.seen,
                route.heard,
                act.range_ft,
                act.elapsed,
                act.wait,
                len(departure.walking),
                list(departure.reserved),
                list(departure.walking),
                list(departure.patrol),
                int(departure.handoff),
            ]
        )
        raise Entered

    with (
        patch.object(m.BATTLE, "play", battle),
        patch.object(m.AREA, "attach", inspect),
        m.trial.try_role(style, args[1], name)
        if style != "reserve"
        else nullcontext({}),
        m.test.pilot.supply.charges(),
    ):
        try:
            m.st.trial(args, "prior")
        except Entered:
            pass
    require(len(frame) == 1, "wrong station")
    return frame[0]


def paid(cfg, j, case, x, y):
    cases = []
    for k, _, reps in entries(x, y):
        args = station_shortfalls.make(cfg, case, [j, *k, 0])
        q = halt(args, k[1], k[2])
        require(q[0] == reps[0][0], "changed clock or equipment")
        cases.append([k, q])
    return [case[0], cases]


def begin(src, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(k),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(k)],
            timeout=2500,
        )
        for k in range(n)
    ]
    errors = [
        x.stderr.decode()[-1400:]
        for x in run_jobs(jobs, n)
        if x.exitcode or x.timed_out or x.error
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        begin(src, out, n)
    else:
        cfg = m.test.bridge.setup(src)
        for j, case, x, y in m.inputs():
            if j % n == int(sys.argv[4]):
                (out / f"{j}.json").write_bytes(encode(paid(cfg, j, case, x, y)))
