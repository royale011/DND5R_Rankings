"""Two disjoint rotations. New draws for every opening, identical partners for all seats."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_ledger as files
    from . import volunteer_range as firing
else:
    import volunteer_ledger as files
    import volunteer_range as firing

base = files.base
WAVES = (362041, 362057)


def fresh():
    t = base.timing.base.trials
    panels = []
    for b in WAVES:
        for i, trio in enumerate(t.cycle.sequence(b)):
            if not i % 24:
                seats = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"confirm/{i}")
            panels.append((10000 * b + i, seats[i % 24], trio))
    require(
        len(panels) == 572
        and not {p[0] for p in panels}.intersection(
            c[0] for c in base.groups.cases("fresh")
        ),
        "same day",
    )
    return panels


def replay(case, deck, inputs):
    heroes, options, boards, cost = inputs
    maps, _ = paths()
    crew, slot = base.groups.crew(case, options)
    seed = case[0]
    entries = []
    for k, index, shipment in files.assigned(case, deck):
        h = crew[slot] = base.timing.base.Stream(seed).hand(heroes[k], slot)
        require(heroes[k][index][0] == h, "wrong growth")
        aim = h.far and h.far.name in firing.FOCUS
        for d in base.tr.DAYS:
            for mode in base.tr.MODES:

                def go(
                    prefer,
                    key=k,
                    team=tuple(crew),
                    s=slot,
                    card=h,
                    day=d,
                    m=mode,
                    cargo=shipment,
                ):
                    stat = Counter()
                    with firing.stop_short(s, card, stat) if prefer else nullcontext():
                        answer = files.crew.probe(
                            key,
                            team,
                            s,
                            seed,
                            m,
                            boards[m],
                            cost,
                            maps[m],
                            day,
                            cargo,
                            "live",
                        )
                    return [dict(stat), answer]

                try:
                    stat, x = go(aim)
                    control = go(False)[1] if aim else None
                    entries.append([index, d, mode, x, stat, control])
                except Exception as e:
                    raise ValueError((k, case, d, mode)) from e
    return entries


@lru_cache(None)
def paths():
    result, info = base.end.full.verify_geometry()
    require(not info["quarantined"], "review maps")
    return result, info


def run(src, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external storage",
    )
    out.mkdir()
    tasks = [
        Job(
            str(i),
            (sys.executable, "-B", __file__, str(src), str(out), str(i), str(n)),
            timeout=4800,
        )
        for i in range(n)
    ]
    bad = []
    for j in run_jobs(tasks, n):
        if j.exitcode != 0:
            print(j.stderr.decode()[-1550:], flush=True)
            bad.append(j.key)
    require(not bad and len(list(out.glob("*.json"))) == 572, "missing confirmation")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    if len(sys.argv) == 4:
        run(src, out, int(sys.argv[3]))
    else:
        data, _, inputs = files.prepare(src)
        deck = files.bundles(data)
        for c in fresh()[int(sys.argv[3]) :: int(sys.argv[4])]:
            path = out / (str(c[0]) + ".json")
            tmp = path.with_suffix(".part")
            tmp.write_text(
                json.dumps([c[0], replay(c, deck, inputs)], separators=(",", ":"))
            )
            tmp.rename(path)
