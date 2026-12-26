"""Keep the road rolls, sample fort exchanges, and verify each spell level that arrived and was actually spent."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure.abveku import Dice
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import spellshot_station as active
else:
    import spellshot_station as active

SITE = active.SITE
N = 8
PLANS = ("original", "guided")


def signature():
    return [sha(Path(__file__).read_bytes()), active.stamp(), N, list(PLANS)]


def execute(settings, lookup, j, rows, proof, number):
    step = SITE.address
    fight = SITE.play
    olddraw = Dice.d
    data = {}
    dice = {}
    seed, order, _ = active.pilot.draws()[j]
    slot = order.index(0)

    def temporary(room, event):
        key = step(room, event)
        require(key.startswith("fort/"), "earlier roll")
        return key if not number else f"{key}/station-repeat/{number}"

    def draw(die, key, n=20):
        value = olddraw(die, key, n)
        if key.startswith(("fort/", "('fort/")):
            require(dice.setdefault((key, n), value) == value, "changed die")
        return value

    def capture(g):
        unit = g.party[slot]
        slots = list(unit.slots)
        used = len(unit.used)
        try:
            return fight(g)
        finally:
            # The portal can transfer control via a non-local exit. Its
            # payment precedes that exit, and must be counted exactly once.
            snapshot = [slots, list(unit.slots), unit.used[used:], g.tick, g.finished]
            require(
                data.setdefault(g.mode, snapshot) == snapshot, "two fights for one path"
            )

    answers = []
    records = {}
    with (
        patch.object(SITE, "address", temporary),
        patch.object(Dice, "d", draw),
        patch.object(SITE, "play", capture),
    ):
        for row in rows:
            mode = row[3]
            if row[2] != "ordinary" or mode not in PLANS:
                continue
            run = proof[mode]
            if not any(z[1] for z in run):
                answers.append([mode, []])
                continue
            snapshots = []
            for index, (g, arrival, _end, confirmed) in enumerate(run):
                if not arrival:
                    continue
                data.clear()
                dice.clear()
                # Re-run only the ruler with a certified arrival.
                request = list(row)
                request[4:] = [[x[index]] for x in row[4:]]
                _, one = active.continue_day(j, [request], lookup, settings)
                current = one[0][1][0]
                require(
                    current[0] == g
                    and encode(current[1]) == encode(arrival)
                    and encode(current[3][0]) == encode(confirmed[0])
                    and (number or encode(current) == encode(run[index]))
                    and g in data
                    and data[g][0] == arrival[3],
                    str(
                        (
                            "changed admission",
                            seed,
                            mode,
                            g,
                            number,
                            current[0] == g,
                            encode(current[1]) == encode(arrival),
                            encode(current[3][0]) == encode(confirmed[0]),
                            encode(current) == encode(run[index]),
                            list(data),
                            arrival[3],
                        )
                    ),
                )
                records[mode, g] = dice.copy()
                snapshots.append([current, data[g]])
            answers.append([mode, snapshots])
    shared = []
    for g in active.play.MODES:
        if not all((m, g) in records for m in PLANS):
            continue
        a, b = [records[m, g] for m in PLANS]
        both = sorted(a.keys() & b.keys())
        require(both and all(a[k] == b[k] for k in both), "independent matched dice")
        shared.append([g, len(both), digest([[k, a[k]] for k in both])])
    return [number, answers, shared]


if __name__ == "__main__":
    src, road, post, out = map(Path, sys.argv[1:5])
    n = int(sys.argv[5])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 6:
        sig = signature()
        require(
            json.loads((post / "inputs.txt").read_bytes()) == sig[1]
            and json.loads((road / "inputs.txt").read_bytes()) == sig[1][1],
            "wrong edition",
        )
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(sig))
        jobs = [
            Job(
                str(i),
                [
                    sys.executable,
                    "-B",
                    __file__,
                    str(src),
                    str(road),
                    str(post),
                    str(out),
                    str(n),
                    str(i),
                ],
                timeout=3000,
            )
            for i in range(n)
        ]
        errors = []
        for x in run_jobs(jobs, n):
            if x.exitcode or x.timed_out or x.error:
                errors.append(x.stderr.decode()[-1028:])
        require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))
    else:
        v, settings = active.game.inventory.config(src)
        lookup = {(i, h, a): d for i, h, k, a, m, d in v}
        token = digest(v)
        for j in range(int(sys.argv[6]), 572, n):
            stamp, (seed, slot, rows) = json.loads((road / f"{j}.json").read_bytes())
            tag, proof = json.loads((post / f"{j}.json").read_bytes())
            require(
                seed == tag == active.pilot.draws()[j][0] and stamp == token,
                "different party",
            )
            entries = [
                execute(settings, lookup, j, rows, dict(proof), i) for i in range(N)
            ]
            (out / f"{j}.json").write_bytes(encode([seed, slot, entries]))
