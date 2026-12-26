"""Two new fixed blocks, two orders, both cohorts and both distance conventions."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import junction_post as gate
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest

trial = gate.trial
ORDERS = ("deliver", "pursue")
BLOCKS = {"archive": (116221001, 119221001), "repeat": (146221001, 148221001)}
SIZE = 128


def questions(side, order):
    require(order in ORDERS and side in trial.run.SIDES, "outside this trial")
    q = trial.run.cases(side, order, None)
    base = {(t["level"], t["grid"]): {k: v for k, v in t.items() if k != "seed"} for t in q}
    require(
        len(base) == 4 and all(t == dict(base[t["level"], t["grid"]], seed=t["seed"]) for t in q),
        "varying setup",
    )
    require(
        {t["seed"] for t in q} == {i + j for i in BLOCKS["archive"] for j in range(SIZE)}, "earlier blocks"
    )
    return [dict(t, seed=start + j) for start in BLOCKS["repeat"] for j in range(SIZE) for t in base.values()]


def execute(folder, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external physical cores only")
    out.mkdir(parents=True, exist_ok=True)
    programs = gate.public()["clock"]
    for side in trial.run.SIDES:
        for order in ORDERS:
            key = order + "-" + side
            codes = load(folder, order + "-links")
            require(codes == programs[order], "changed program")
            qs = questions(side, order)
            print(key, len(qs), flush=True)
            if not (out / (key + ".gz")).exists():
                rows = trial.stage.ed.ed.grid.play(folder, codes, qs, side, n)
                record(out, key, rows)
            rows = load(out, key)
            require([x["q"] for x in rows] == qs, "incomplete repeat")
            print(key, len(rows), digest(rows), flush=True)


def controls(clock, probe, out, n):
    """Read the same junction without scores. Pair every triggered camp by side and ruler."""
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external physical cores only")
    meta = gate.public()
    for order, directory, codes in (
        ("probe", probe, meta["programs"]["probe"]),
        ("regroup", clock, meta["clock"]["regroup"]),
    ):
        for side in trial.run.SIDES:
            key = order + "-" + side
            require(
                load(directory, "links" if order == "probe" else order + "-links") == codes, "changed control"
            )
            qs = control_queries(side, order, out)
            print(key, len(qs), flush=True)
            if not (out / (key + ".gz")).exists():
                record(out, key, trial.stage.ed.ed.grid.play(directory, codes, qs, side, n))
            rows = load(out, key)
            require([r["q"] for r in rows] == qs, "wrong controls")
            print(key, len(rows), digest(rows), flush=True)


def control_queries(side, order, out):
    if order == "probe":
        return questions(side, "pursue")
    require(order == "regroup", "unverified branch")
    # Include the opposite ruler (if the road was won) and the other
    # team's policy when testing what the same order would have cost.
    requested = set()
    for who in trial.run.SIDES:
        for obs in load(out, "probe-" + who):
            if obs["won"] and trial.audit.declared(obs)["regular", "unknown"] == "regroup":
                requested.add(trial.run.TRIAL.addr(obs)[:2])
    return [
        trial.run.query(r["q"], "unled")
        for r in load(out, "probe-" + side)
        if r["won"] and trial.run.TRIAL.addr(r)[:2] in requested
    ]


if __name__ == "__main__":
    clock, out, n = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
    execute(clock, out, n)
    controls(clock, Path(sys.argv[4]), out, n)
