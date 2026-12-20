"""Replay the complete full party with legal reactions. Reuse only the incapable control."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs as common
from . import shaft_order as seats
from . import shaft_react as rx
from . import shaft_runs as sim
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

TAGS = (*sim.ARMS, *seats.PLANS)
CONTROLS = {"cave": ("chamber", False), "self": ("off", True), "combined": ("chamber", True)}


def fresh(work):
    return {
        "main": rx.edition(work / "trigger", work / "programs" / load(work, "package")),
        "offshoot": rx.edition(work / "trigger", work / "offshoot" / load(work, "order")["full"]),
    }


def questions(tag):
    if tag in CONTROLS:
        guard, fall = CONTROLS[tag]
        return [dict(q, guard=guard, fall=fall) for q in sim.cases("shelf")]
    if tag not in seats.PLANS:
        return [dict(q, guard="day", fall=True) for q in sim.cases(tag)]
    ref, key = seats.PLANS[tag]
    return [dict(q, seats=key, guard="day", fall=True) for q in sim.cases(ref)]


def run(work, n, keys):
    require(
        not work.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and set(keys) <= {*TAGS, *CONTROLS},
        "external replay",
    )
    if not (work / "react.gz").exists():
        src = fresh(work)
        folder = src["main"] / "adventure"
        starts = list(common.field_window.cases("1A"))
        records = common.jobs([*common.NODE, str(folder / "check-start.mjs"), str(folder)], starts, n, 2)
        require([r["q"] for r in records] == starts, "start pair")
        record(work, "react-start", records)
        record(work, "react", {k: f.name for k, f in src.items()})
        print("starts", len(records), digest(records), flush=True)
    inputs = {k: work / "trigger" / v for k, v in load(work, "react").items()}
    for tag in keys or (*TAGS, *CONTROLS):
        p = inputs["offshoot" if tag in seats.PLANS else "main"]
        verify_bundle(p, p.name)
        rows = common.work(p, questions(tag), n)
        record(work, "paid-" + tag, rows)
        print(tag, len(rows), sum(x["reason"] == "delivered" for x in rows), digest(rows), flush=True)
        verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
