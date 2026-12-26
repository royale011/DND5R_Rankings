"""All 286 trios per batch including groups that could never attempt a withdrawal."""

import json
import sys
from pathlib import Path

from . import relief_road as road
from . import timely_trials as common
from .chain_catalog import require
from .station_trials import dispatch


def trial(case, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = common.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    results = []
    for key, hands in jobs:
        name = key[0]
        h = crew[hero] = rng.hand(hands, hero)
        forms[hero] = common.choose(name, h)
        for mode, panel in sorted(panels.items()):
            runs = []
            proofs = {}
            try:
                for method in road.PLANS:
                    if (
                        len(runs) >= 2
                        and not runs[1][road.FIELDS.index("ready")]
                        and seed % 10000 not in (0, 25)
                    ):
                        runs.append(runs[1])
                        continue
                    r, proof = road.run(method, tuple(crew), forms, seed, hero, mode, panel, cost)
                    runs.append([r[k] for k in road.FIELDS])
                    if proof:
                        proofs[method] = proof
                if not runs[1][road.FIELDS.index("ready")]:
                    require(all(runs[0] == z for z in runs), "no reader and no prepared spell")
                results.append([name, mode, runs, proofs])
            except Exception as e:
                raise ValueError((seed, name, mode, method)) from e
    return [seed, hero, results]


def work(args):
    *folders, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = common.load(folders, health, "old")
    data = []
    for c in sorted(common.cases("old") + common.cases("new"))[i::n]:
        row = trial(c, *inputs)
        data.append(row)
        (out / f"{c[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("relief_road_trials", sys.argv[1:-1], int(sys.argv[-1]))
