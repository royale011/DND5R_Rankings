"""Matched ordinary, cautious and pressure paths. Use only source-owned roles."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import lane_results, lane_runs
from . import well_edition as edition
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

DEFAULT = {
    "mode": "fight",
    "bump": "floor",
    "feather": True,
    "sight": 10,
    "brace": True,
    "cover": 0,
    "aid": True,
}
ARMS = {
    "closed": ("normal", {"mode": "closed"}),
    "open": ("normal", {}),
    "hands": ("normal", {"mode": "hands"}),
    "empty": ("normal", {"bump": "clear"}),
    "column": ("normal", {"bump": "column"}),
    "noFeather": ("normal", {"feather": False}),
    "tight": ("normal", {"bump": "column", "brace": False}),
    "rock": ("normal", {"cover": 2}),
    "withoutAid": ("normal", {"aid": False}),
    "watch": ("watch", {}),
    "early": ("second", {}),
    "late": ("last", {}),
    "signal": ("sign", {}),
    "order": ("turn", {}),
}


def questions(tag, side):
    prev, settings = ARMS[tag]
    return [dict(q, well={**DEFAULT, **settings}) for q in lane_results.question(prev, side)]


def parents(parent):
    old = lane_results.public()
    base = {k: v for k, v in edition.parents(parent).items()}
    return {**base, **{"time" + k: parent / "clock" / old["variants"][k] for k in ("main", "1", "2")}}


def select(tag, side, l):
    key = "main" if side == "full" else str(l)
    if tag in ("early", "late"):
        return "order" + ("" if side == "full" else key)
    return ("time" if tag in ("signal", "order") else "") + key


def play(work, roots, tag, side, n, qs):
    rows = {}
    for level in (0,) if side == "full" else (1, 2):
        code = roots[select(tag, side, level)]
        home = work / "programs" / code
        verify_bundle(home, code)
        for x in lane_runs.engine.work(home, [q for q in qs if not level or q["level"] == level], n):
            q = x["q"]
            rows[q["level"], q["seed"], q["grid"]] = x
        verify_bundle(home, code)
    require(len(rows) == len(qs), "missing or duplicate role")
    return [rows[q["level"], q["seed"], q["grid"]] for q in qs]


def pinned(work, parent):
    work.mkdir(exist_ok=True)
    p = {k: edition.build(work / "programs", v).name for k, v in parents(parent).items()}
    if not (work / "links.gz").exists():
        record(work, "links", p)
    require(p == load(work, "links"), "new runtime needs a different output directory")
    return p


def run(parent, work, n, keys):
    require(
        1 <= n <= 16
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (parent, work))
        and set(keys) <= set(ARMS),
        "check inputs",
    )
    roots = pinned(work, parent)
    for tag in keys or ARMS:
        for side in ("full", "ref"):
            qs = questions(tag, side)
            rows = play(work, roots, tag, side, n, qs)
            key = side + "-" + tag
            record(work, key, rows)
            print(key, len(rows), sum(r["delivered"] for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
