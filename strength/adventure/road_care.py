"""Pay for short treatment after a road evacuation. Keep the actual surviving passengers."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import sortie_care
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import road_inventory as check
else:
    import road_inventory as check

travel = check.travel
replay = check.replay


def moment(home):
    return [
        home.tick,
        [
            [
                *check.character(p, p.i in home.passengers),
                p.stock["lay"],
                p.stock["wind"],
                list(p.slots),
                [list(a) for a in p.used],
            ]
            for p in home.party
        ],
    ]


def observe(args):
    seen = []
    clone = travel.copy

    def remember(b):
        value = clone(b)
        if isinstance(b, check.replay.replay.talk.Mind):
            seen.append(value)
        return value

    with patch.object(travel, "copy", remember):
        stamp, first = check.capture(args)
    require(len(seen) == 1, "wrong first trip")
    g = seen[0]
    initial = moment(g)
    require(initial[0] == first[1] and len(g.party) == 4, "different hold")
    g.order = [(0, 0, q) for q in g.queue if q in g.passengers]
    require(len(g.order) == len(set(g.passengers)), "uncharged turn")
    cases = []
    for _ in range(6):
        if all(
            p.awake and 2 * p.hp > p.life.maximum
            for p in g.party
            if p.i in g.passengers and not p.life.dead
        ):
            break
        actions = sortie_care.recover(g)
        cases.append([actions, moment(g)])
        require(
            all(not p.life.dying for p in g.party), "requires a second emergency check"
        )
        if not actions and all(
            p.awake or not p.hp for p in g.party if p.i in g.passengers
        ):
            break
    return [stamp, digest(first), initial, cases]


def run(src, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2100,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.error or x.timed_out:
            errors.append((x.key, x.stderr.decode()[-710:]))
    require(not errors, str(errors[:2]))


def worker(src, out, n, i):
    ledger = replay.replay.led
    start, _, cfg = ledger.prepare(src)
    jobs, opt, panels, cost = cfg
    deck = ledger.bundles(start)
    for j, case, active in check.departures():
        if j % n != i:
            continue
        seed = case[0]
        crew, slot = replay.replay.base.groups.crew(case, opt)
        assigned = list(ledger.assigned(case, deck))
        rows = []
        for ix, h, grid, signature in active:
            key, k, pack = assigned[ix]
            require(h == k, "wrong career")
            crew[slot] = jobs[key][h][0]
            try:
                result = observe(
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
            except Exception as ex:
                raise ValueError((seed, ix, grid, str(ex))) from ex
            require(result[0] == signature, "control changed")
            rows.append([ix, h, grid, *result])
        (out / f"{j}.json").write_bytes(encode([seed, rows]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
