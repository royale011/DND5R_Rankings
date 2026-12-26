"""Fresh road starts for 1A. Select the actual party roles before any later die is available."""

import sys
from collections import defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import branch_roads as old
from . import convoy_inputs as intel
from . import priority_runs as road
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

# Distinct continuous ranges; the two panels are interleaved for checkpointing.
STARTS = (213122001, 227122001, 236122001, 249122001)
SIZE = 128
LEVELS = (1, 2)
MODES = old.GRIDS
SIDES = old.SIDES
PEOPLE = old.f.PEOPLE
PROTOCOL = {
    "edition": "return-1A-v1",
    "first": STARTS,
    "length": SIZE,
    "levels": LEVELS,
    "grids": MODES,
    "order": "regular",
    "posture": "scout",
    "parties": SIDES,
    "reactions": "quiet",
    "investigators": "exact d4",
    "nested": 1,
    "role": "new-openings",
    "rankEligible": False,
}


def starts():
    unique = [a + i for i in range(SIZE) for a in STARTS]
    require(
        len(set(unique)) == len(unique)
        and not set(unique).intersection(old.seeds(0, old.END)),
        "overlap",
    )
    return unique


def panel(seed):
    for i, a in enumerate(STARTS):
        if a <= seed < a + SIZE:
            return "AB"[i // 2]
    raise ValueError("unregistered opening")


def template(side, level, grid):
    source = road.questions(side, "pursue")
    return next(q for q in source if q["level"] == level and q["grid"] == grid)


@lru_cache(None)
def questions(side):
    defaults = {(l, g): template(side, l, g) for l, g in product(LEVELS, MODES)}
    return [
        dict(defaults[l, g], seed=s)
        for s in starts()
        for l, g in product(LEVELS, MODES)
    ]


def codes(home):
    version = road.gate.public()
    folder = home / "day" / "probe"
    ids = load(folder, "links")
    require(
        ids == version["programs"]["probe"]
        and load(home / "clock", "pursue-links") == version["clock"]["pursue"],
        "different decision point",
    )
    for h in ids.values():
        verify_bundle(folder / "programs" / h, h)
    return ids


def freeze(home, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external runs only")
    out.mkdir(exist_ok=True, parents=True)
    stamp = {
        "protocol": PROTOCOL,
        "programs": codes(home),
        "inputs": {s: digest(questions(s)) for s in SIDES},
    }
    if not (out / "plan.gz").exists():
        record(out, "plan", stamp)
    require(digest(load(out, "plan")) == digest(stamp), "changed roster")
    return stamp


def run(home, out, n):
    require(1 <= n <= 16, "physical workers")
    ids = freeze(home, out)["programs"]
    for s in SIDES:
        qs = questions(s)
        allrows = []
        for i in range(0, len(qs), 112):
            part = qs[i : i + 112]
            tag = s + "-" + str(i)
            if not (out / (tag + ".gz")).exists():
                rows = road.trial.stage.ed.ed.grid.play(
                    home / "day" / "probe", ids, part, s, n
                )
                record(out, tag, rows)
            rows = load(out, tag)
            require([x["q"] for x in rows] == part, "changed road")
            allrows += rows
            print(tag, len(rows), flush=True)
        if not (out / (s + ".gz")).exists():
            record(out, s, allrows)
        require(load(out, s) == allrows, "different census")


def request(s, l, g, seed, pick):
    # Use the same signed party and approach template. The role and actual
    # road seed come from the new probe; no old encounters or results enter.
    t = {"side": s, "level": l, "grid": g, "seed": old.PREFIXES[0], "regular": pick}
    return dict(old.request(t), seed=seed)


def choices(home, out):
    freeze(home, out)
    groups = defaultdict(list)
    for side in SIDES:
        roster = {lv: intel.sheet(home / "clock", lv, side) for lv in LEVELS}
        data = load(out, side)
        require([r["q"] for r in data] == questions(side), "missing probe")
        for x in data:
            t = x["q"]
            require(not x["coverage"], "unexpected rank approval")
            lv, g, s = t["level"], t["grid"], t["seed"]
            choice, reason = intel.decisions(x, roster[lv])["regular"]
            if x["won"]:
                require(choice != "lost", "missing departure")
            else:
                require(choice == "lost", "advance after road defeat")
            key = old.key(side, lv)
            groups[key].append((x, reason, request(side, lv, g, s, choice)))
    return groups


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
