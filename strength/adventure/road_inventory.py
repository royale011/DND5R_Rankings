"""After landing, retain the actual actors and payments. No free way back from town."""

import json
import lzma
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import road_safety as proof
from strength.adventure import road_verdict as replay
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

travel = replay.replay.trip
route = travel.travel


def character(p, present):
    return [
        p.name,
        int(present),
        p.hp,
        p.life.maximum,
        int(p.life.dead),
        int(p.life.stable),
        int(p.awake),
        int(bool(p.rage)),
        int(bool(p.silenced)),
        int(route.TELEPORT in p.available),
        sum(p.slots[6:]),
        sum(p.slots0[6:]),
        len(p.used),
        int(any(p.level(k) == 13 for k in route.SCROLL_CLASSES)),
    ]


def capture(args):
    notes = []
    arrival = travel.arrival
    copy = travel.copy

    def stop(g):
        instances = []

        def duplicates(p):
            v = copy(p)
            if p is g:
                instances.append(v)
            return v

        begin = g.tick
        with patch.object(travel, "copy", duplicates):
            arrival(g)
        require(len(instances) == 1, "missing landing")
        position = instances[0]
        seal = position.tick
        legs = []
        for i, who in enumerate(position.team):
            original = g.team[i]
            require(
                who is not original
                and who.i == i
                and original.i == i
                and all(a <= b for a, b in zip(who.slots, original.slots, strict=True)),
                "refill or swapped payment",
            )
            legs.append(
                [
                    character(original, i in g.passengers),
                    character(who, i in g.passengers),
                ]
            )
        notes.append([begin, seal, list(g.passengers), g.owner_scroll, g.owner, legs])

    with patch.object(travel, "arrival", stop):
        evidence = replay.intercept(args)
    require(len(notes) == 1, "missing departure")
    return [digest(evidence), notes[0]]


def departures():
    with lzma.open(proof.PUBLIC / proof.TAPE) as f:
        for i, case in enumerate(replay.replay.model.fresh()):
            seed, events = json.loads(next(f))
            require(seed == case[0], "other seed")
            yield (
                i,
                case,
                [
                    (ix, h, grid, digest([s, *t]))
                    for ix, h, grid, arm, s, *t in events
                    if arm == "respond" and s[5] + s[6]
                ],
            )
        require(not f.read(1), "surplus departure")


def worker(src, out, n, i):
    ledger = replay.replay.led
    initial, _, cfg = ledger.prepare(src)
    jobs, opt, panels, cost = cfg
    deck = ledger.bundles(initial)
    for j, case, active in departures():
        if j % n != i:
            continue
        seed = case[0]
        crew, slot = replay.replay.base.groups.crew(case, opt)
        assigned = list(ledger.assigned(case, deck))
        rows = []
        for ix, h, grid, signature in active:
            key, k, pack = assigned[ix]
            require(h == k, "other career")
            crew[slot] = jobs[key][h][0]
            code, receipt = capture(
                (
                    tuple(crew),
                    slot,
                    seed,
                    grid,
                    key,
                    cost,
                    panels[grid],
                    pack,
                    "respond",
                )
            )
            require(code == signature, "control changed")
            rows.append([ix, h, grid, code, receipt])
        (out / f"{j}.json").write_bytes(encode([seed, rows]))


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2000,
        )
        for i in range(n)
    ]
    errors = []
    for t in run_jobs(jobs, n):
        if t.exitcode or t.error or t.timed_out:
            errors.append([t.key, t.stderr.decode()[-665:]])
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "missing openings")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
