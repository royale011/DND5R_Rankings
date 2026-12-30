"""Check who is still at the station when the original party ceases to act."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import stages_report as day
from strength.adventure import volunteer_recovery as correction
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

engine = day.play
later = engine.POST
source = engine.archived
GRIDS = sorted(engine.MODES)


def inputs():
    with lzma.open(source.PUBLIC / source.TAPE) as events:
        for j, case in enumerate(engine.play.model.fresh()):
            seed, runs, _static, guard = json.loads(next(events))
            require(seed == case[0], "changed seed")
            annotations = {
                (label, i, m): v for label, i, m, v in guard if label == "respond"
            }
            needs = []
            for n, (h, grid, asset) in enumerate(runs):
                ix = n // 2
                require(grid == GRIDS[n % 2], "different ruler")
                change = annotations.get(("respond", ix, grid))
                status, row = source.apply_guard(
                    Counter(), asset, annotations, ("respond", ix, grid)
                )
                facts = day.assess(status, row, case[1].index(0))
                stage = "other"
                if facts["finish"]:
                    stage = "delivered"
                elif row is None:
                    stage = "retreat"
                elif facts["dead"] == 4:
                    stage = "dead"
                elif not facts["arrived"]:
                    stage = "halted" if status[10] else "mountain"
                else:
                    _, where, remaining = row[2]
                    follow = remaining.get("fork", remaining.get("wait", {}))
                    if where == "offsite" and follow.get("stop") == "fallen":
                        stage = "check"
                    elif where == "home":
                        stage = "postwithdraw"
                    else:
                        stage = "contact"
                needs.append(
                    [
                        ix,
                        h,
                        grid,
                        stage,
                        status[:11],
                        None if row is None else row[:2],
                        row[2] if facts["arrived"] else None,
                        asset,
                        change,
                    ]
                )
            require(not annotations and len(needs) == 82, "lost guard")
            yield j, case, needs
        require(not events.read(1), "more rolls")


def person(p):
    return [
        p.i,
        bool(p.active),
        int(p.hp),
        bool(p.life.stable),
        bool(p.life.dead),
        bool(p.life.dying),
        bool(p.focus),
        bool(p.burn),
        bool(p.awake),
    ]


def capture(args, prior):
    choose = later.trial.tally
    summary = []
    tracking = []
    previous = engine.play.attempt

    def note(*a, **kw):
        result = previous(*a, **kw)
        tracking.append(result[1][2])
        return result

    march = []
    attach = engine.FIRST.Delivery.attach

    def arrival(g, game, departure, *a, **kw):
        attach(g, game, departure, *a, **kw)
        march.append(
            [
                list(departure.walking),
                list(departure.reserved),
                [person(p) for p in game.party],
                g.committed.elapsed,
            ]
        )

    def assess(g, split, v, met):
        detail = choose(g, split, v, met)
        if v is not None or split.evacuated or met or detail["stop"] != "fallen":
            return detail
        require(not g.departed_ids, "wrong route")
        summary.append(
            [
                [person(p) for p in g.party],
                sorted(str(q.i) for q in g.live() if q.awake),
                sorted(g.station.withdrawn),
                g.tick,
                g.station.aid_at,
                g.boss,
                sorted(g.station.defeated),
                bool(g.pending),
                g.courier,
            ]
        )
        return detail

    with (
        patch.object(engine.play, "attempt", note),
        patch.object(engine.FIRST.Delivery, "attach", arrival),
        patch.object(later.trial, "tally", assess),
    ):
        z = engine.trial(args, "prior")
    require(
        len(summary) <= 1
        and len(tracking) == 1
        and march
        and all(r == march[0] for r in march)
        and encode(z[:2]) == encode(prior[4:6]),
        "changed movement",
    )
    late = tracking[0]
    different = digest(late) != digest(prior[6])
    if different:
        require(prior[8]["same"] and prior[8]["checks"], "unexplained change")
        # Independently replay the earlier corrected program, *including*
        # the detailed third return item. Never copy a ledger from a different ending.
        revised = []

        def hear(*a, **kw):
            result = previous(*a, **kw)
            revised.append(result[1][2])
            return result

        with patch.object(engine.play, "attempt", hear):
            same = correction.recount(args, prior[7])
        require(
            digest(same) == digest(prior[8])
            and [digest(t) for t in revised] == [digest(late)],
            "different earlier correction",
        )
    return [*prior[:3], march[0], summary, late if different else None]


def stamp():
    return [
        sha(Path(__file__).read_bytes()),
        sha(Path(correction.__file__).read_bytes()),
        day.metadata(),
        sha((source.PUBLIC / source.TAPE).read_bytes()),
    ]


def collect(src, out, n, worker):
    data = engine.play.led
    cards, _, cfg = data.prepare(src)
    pool = data.bundles(cards)
    heroes, opt, boards, cost = cfg
    for j, case, needs in inputs():
        if j % n != worker:
            continue
        seed = case[0]
        team, slot = engine.play.base.groups.crew(case, opt)
        poses = list(data.assigned(case, pool))
        receipts = []
        for ix, h, grid, kind, *_unused in needs:
            if needs[ix * 2 + GRIDS.index(grid)][8] is None:
                continue
            key, k, supply = poses[ix]
            require(k == h, "wrong hand")
            team[slot] = heroes[key][h][0]
            args = (
                tuple(team),
                slot,
                seed,
                grid,
                key,
                cost,
                boards[grid],
                supply,
                "respond",
            )
            item = needs[ix * 2 + GRIDS.index(grid)]
            try:
                receipts.append(capture(args, item))
            except Exception as exc:
                raise ValueError((seed, ix, grid, str(exc))) from exc
        (out / f"{j}.json").write_bytes(encode([seed, receipts]))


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
                timeout=4400,
            )
            for i in range(n)
        ]
        failures = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.error or x.timed_out:
                failures.append(x.stderr.decode()[-1225:])
                if len(failures) == 1:
                    print(failures[0], flush=True)
        require(
            not failures and len(list(out.glob("*.json"))) == 572, str(failures[:1])
        )
    else:
        collect(src, out, n, int(sys.argv[4]))
