"""Reproduce independent encounter batches, one process per physical core."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import choice_people as cp
from strength.adventure import timely_trials as t
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

if __package__:
    from . import volunteer_crew as probe
    from . import volunteer_post as post
    from . import volunteer_trios as suite
else:
    import volunteer_crew as probe
    import volunteer_post as post
    import volunteer_trios as suite


def continuation(case, cfg, data):
    cards, opt, panels, cost, _ = cfg
    seed = case[0]
    party, hero = cp.crew(case, opt)
    lines = []
    recorded, rows = json.loads((data / (str(seed) + ".json")).read_bytes())
    require(recorded == seed and len(rows) == 56, "wrong previous run")
    for who, index, day, m, segments in rows:
        if day != "station":
            continue
        original = dict(zip(suite.DETAIL, segments[-1]))
        if not original["arrived"] or original["task"]:
            continue
        h = party[hero] = t.base.Stream(seed).hand(cards[who], hero)
        require(cards[who][index][0] == h, "changed seat")
        with patch.object(suite.kits.fort_units.Body, "__init__", suite.kits.prepaid):
            result = post.play(tuple(party), hero, seed, m, panels[m], cost, original)
        lines.append((who, m, result))
    return lines


def part(mode, src, data, out, i, n, count):
    extra = mode == "routes"
    cfg = probe.registry(src) if extra else suite.prepare(src)
    for case in cp.cases("fresh")[:count][i::n]:
        seed = case[0]
        rows = probe.play(case, cfg) if extra else continuation(case, cfg, data)
        p = out / (str(seed) + ".json")
        tmp = p.with_suffix(".part")
        tmp.write_text(json.dumps([seed, rows], separators=(",", ":")))
        tmp.rename(p)


def batch(mode, src, data, out, n, count=572):
    require(
        mode in ("routes", "post")
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and count in (4, 16, 572),
        "bad day",
    )
    out.mkdir()
    errors = []
    tasks = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                __file__,
                "worker",
                mode,
                str(src),
                str(data),
                str(out),
                str(i),
                str(n),
                str(count),
            ),
            timeout=4800,
        )
        for i in range(n)
    ]
    for row in run_jobs(tasks, n):
        if row.exitcode:
            errors.append((row.key, row.stderr[-1900:].decode()))
            print(errors[-1], flush=True)
    require(not errors, "unresolved run")
    rows = [
        json.loads((out / (str(case[0]) + ".json")).read_bytes())
        for case in cp.cases("fresh")[:count]
    ]
    print(len(rows), digest(rows))


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        part(sys.argv[2], *map(Path, sys.argv[3:6]), *map(int, sys.argv[6:]))
    else:
        batch(sys.argv[1], *map(Path, sys.argv[2:5]), *map(int, sys.argv[5:]))
