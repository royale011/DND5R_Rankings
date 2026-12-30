"""Frozen ordinary 1A decisions, before splitting any future random streams."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_pool as pool
from . import custody_report as prior
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

f = pool.f
c = pool.c
LEVELS = (1, 2)
GRIDS = ("square", "alternating")
SIDES = ("full", "ref")
PREFIXES = (116221001, 119221001, 146221001, 148221001)
DEVELOP = 16
END = 128
NODES = ("post", "west", "den")
SIZES = (1, 2, 4, 8)
CHECKS = (64, 128, 256, 448)
PLAN = {
    "level": LEVELS,
    "grid": GRIDS,
    "arm": "regular",
    "posture": "scout",
    "assume": "quiet",
    "earlier": PREFIXES,
    "pilotOffsets": [0, DEVELOP],
    "confirmOffsets": [DEVELOP, END],
    "nodes": NODES,
    "localCounts": SIZES,
    "checkpoints": CHECKS,
    "primaryGoal": "paired-delivery",
    "tolerancePP": [1, 2, 5],
    "alpha": "1/20",
    "candidate": "first-arrival-only",
    "death": "separate",
    "rankEligible": False,
}


def seeds(start, stop):
    return [start0 + i for i in range(start, stop) for start0 in PREFIXES]


def request(r):
    who = r["regular"]
    arm = (
        "split"
        if who in f.PEOPLE
        else "together"
        if who in ("lost", "deliver")
        else "local"
    )
    q = f.request(r, arm, "scout")
    return dict(q, custody="quiet", lanePlan="both")


def inputs():
    f.earlier.report.public()
    rows = f.earlier.report.read(f.earlier.report.PUBLIC / "decisions.csv.gz")
    data = {
        (r["side"], int(r["level"]), r["grid"], int(r["seed"])): request(r)
        for r in rows
    }
    require(len(data) == len(rows) == 4096, "unmatched roster")
    return data


def anchor(root):
    programs = load(root / "pool", "links")
    require(programs == prior.public()["programs"]["pool"], "different executable")
    for h in programs.values():
        verify_bundle(root / "pool" / "programs" / h, h)
    return programs


def key(side, l):
    return "main" if side == "full" else str(l)


def cases(data):
    groups = {k: [] for k in pool.KEYS}
    for seed in seeds(DEVELOP, END):
        for side in SIDES:
            for l in LEVELS:
                for grid in GRIDS:
                    groups[key(side, l)].append(data[side, l, grid, seed])
    return groups


def run(root, out, n):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    codes = anchor(root)
    data = inputs()
    groups = cases(data)
    out.mkdir(exist_ok=True, parents=True)
    stamp = {
        "protocol": PLAN,
        "programs": codes,
        "requests": digest(list(groups.items())),
    }
    if not (out / "frozen.gz").is_file():
        record(out, "frozen", stamp)
    require(digest(load(out, "frozen")) == digest(stamp), "changed enrollment")
    # Do not duplicate the immutable runtime. Prefix cache is outside the checkout.
    for name, qs in groups.items():
        base = []
        for phase in ("aid", "faces"):
            tag = phase + "-" + name
            if phase == "faces":
                qs = [q for x in base for q in pool.complement(x)]
            h = codes[tag]
            folder = root / "pool" / "programs" / h
            if not (out / (tag + ".gz")).exists():
                chunks = []
                for i in range(0, len(qs), 84):
                    part = tag + "-b" + str(i)
                    page = qs[i : i + 84]
                    if not (out / (part + ".gz")).exists():
                        record(out, part, f.engine.run_block(folder, page, n))
                    result = load(out, part)
                    require([x["q"] for x in result] == page, "stale part")
                    chunks += result
                    print(tag, i, len(page), flush=True)
                record(out, tag, chunks)
            rows = load(out, tag)
            require([x["q"] for x in rows] == qs, "incomplete plan")
            verify_bundle(folder, h)
            if phase == "aid":
                base = rows
            print(tag, "locked", len(rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
