"""Held-out test of the only repeated alliance reversal. Match all four parties by opening."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import fort_access as access
from . import fort_trials as trial
from .chain_catalog import require
from .station_trials import dispatch

SEEDS = (784907, 784931)
N = 2048
KEYS = tuple(
    (k, "base" if k == "Rogue" else "replacement", "", anchor)
    for anchor in ("adventurers", "mobile")
    for k in ("Rogue", "Ref")
)
MEASURE = (
    "allied",
    "forceAllied",
    "court",
    "roof",
    "firstLoss",
    "attempted",
    "raised",
    "partyDamage",
    "combatRounds",
    "slots",
    "ownUp",
    "otherUp",
    "norUp",
    "pending",
    "window",
)


def paired(row, values):
    # Controls in the same seed always enter on the same ruler.
    for key in MEASURE:
        a, b, c, d = (v[key] for v in values)
        gap = (c - a) - (d - b)
        for name, v in zip(
            ("original", "replacement", "changed", "otherReplacement"), (a, b, c, d), strict=True
        ):
            row[key + "/" + name] += v
        row[key + "/delta"] += gap
        row[key + "/squares"] += gap * gap
        if key in ("allied", "forceAllied"):
            word = "".join(str(i) for i in (a, b, c, d))
            row[key + "/" + word] += 1
            row[key + "/benefit"] += int(gap > 0)
            row[key + "/loss"] += int(gap < 0)


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    data = trial.load(paths, trial.SIGNATURE)
    panels, _ = trial.fields()
    extra = access.extensions(data)
    jobs = {j[0]: j for j in trial.roster(data, "roster")}
    values = []
    for b in SEEDS:
        for j in range(i, N, n):
            seed = 10000 * b + j
            for mode, panel in panels.items():
                tally = Counter()
                cells = []
                for k in KEYS:
                    f = access.instance(jobs[k], seed, "company", mode, panel, "hundred", extra)
                    r = f.play()
                    r["window"] = int(r["stop"] == "window")
                    r["forceAllied"] = r["allied"]
                    if r["clear"] and not r["met"]:
                        r["forceAllied"] += access.examine(f, r)["force"]
                    require(r["allied"] <= r["forceAllied"] <= r["clear"], "unearned meeting")
                    cells.append(r)
                paired(tally, cells)
                # A seed is the unit of comparison. No reroll after seeing any result.
                values.append((mode, b, seed, tally))
    (out / f"{i}.json").write_text(json.dumps(values), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("fort_follow", sys.argv[1:-1], int(sys.argv[-1]))
