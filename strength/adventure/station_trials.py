"""Initiative and spell contests in the courtyard and office, at one opening per seed."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from .chain_catalog import require
from .militia_replay import draw, tape, tasks
from .station_cards import load
from .station_controls import lineup, methods
from .station_grid import build
from .station_party import Yard, tables
from .trail_trials import NAMES
from .validation import digest

SIGNATURE = "16b2e449870f56c90b32f66af69290f3bd068d04c5f5989ce3de3c05ffe82987"
SEEDS = {"all": (946103, 946139), "fresh": (435127, 435133)}
SIZES = {"all": 128, "fresh": 2048}
CHECKS = (
    "sight",
    "nearLimit",
    "step",
    "stepNeed",
    "forward",
    "blind",
    "noWall",
    "noGrantedWall",
    "noCounter",
    "spent",
    "afterBlades",
    "noDispel",
    "limited",
    "holdReaction",
    "waitOnce",
    "reactOnly",
)


def conditions(name):
    return {k: v for k, v in methods().items() if name == "all" or k in CHECKS}


def jobs(roster, name):
    return [t for t in tasks(roster) if name == "all" or t[0][0] in NAMES]


def setup():
    grids, decision = build()
    return {
        k: {name: tables(row) for name, row in entries.items()}
        for k, entries in grids.items()
        if k not in decision["quarantined"]
    }, decision


def batch(t, name, b, panels, n=None):
    require(b in SEEDS[name], "wrong series")
    cases = conditions(name)
    count = n or SIZES[name]
    out = {m + "/" + k: Counter() for m in panels for k in cases}
    for x in range(count):
        seed = b * 10000 + x
        kit = lineup(draw(t, seed))
        rolls = tape(seed)
        for m, frames in panels.items():
            results = {}
            for label, c in cases.items():
                r = Yard(frames[c.span], kit, rolls, c).run()
                results[label] = r
                sums = out[m + "/" + label]
                sums.update(r)
                ref = results["nearLimit" if label in ("step", "stepNeed", "forward") else "sight"]
                sums["preventedBreach"] += int(not r["open"] and ref["open"])
                sums["newBreach"] += int(r["open"] and not ref["open"])
                sums["extraDown"] += int(r["partyDown"] > ref["partyDown"])
                sums["lessDown"] += int(r["partyDown"] < ref["partyDown"])
            require(
                not results["blind"]["interrupted"] and not results["blind"]["counterHall"],
                "saw through wall",
            )
    return t[0], b, out


def shard(args):
    name = args[0]
    *paths, out = map(Path, args[1:9])
    i, n = map(int, args[9:])
    cards = load(*paths, SIGNATURE)
    p, _ = setup()
    queue = [(t, b) for t in jobs(cards, name) for b in SEEDS[name]]
    result = [batch(t, name, b, p) for t, b in queue[i::n]]
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


def dispatch(module, files, n):
    out = Path(files[-1])
    require(not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external location")
    out.mkdir()
    queued = [
        Job(
            str(i),
            (sys.executable, "-B", "-m", "strength.adventure." + module, "part", *files, str(i), str(n)),
            timeout=3600,
        )
        for i in range(n)
    ]
    for j in run_jobs(queued, n):
        require(j.exitcode == 0, str(j.stderr[-1050:]))
        print(j.key, "ok", flush=True)
    data = sorted(z for i in range(n) for z in json.loads((out / f"{i}.json").read_bytes()))
    (out / "sums.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf8")
    print(len(data), digest(data))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        shard(sys.argv[2:])
    else:
        dispatch("station_trials", sys.argv[1:-1], int(sys.argv[-1]))
