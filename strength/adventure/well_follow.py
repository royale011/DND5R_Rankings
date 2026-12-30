"""Turn-by-turn continuation after a visible clearance. Frozen parent for the wait control."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import well_runs as base
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest

HERE = Path(__file__).parent
ARMS = {
    "exit": ("open", {}),
    "bump": ("column", {}),
    "fall": ("tight", {}),
    "sides": ("empty", {}),
    "reserve": ("noFeather", {}),
    "noAid": ("withoutAid", {}),
    "cover": ("rock", {}),
    "hold": ("watch", {}),
    "known": ("signal", {}),
    "shown": ("order", {}),
    "second": ("early", {}),
    "last": ("late", {}),
}


def build(root, parent):
    files = opened(parent)
    script = (HERE / "well_exit.js.inc").read_text()
    install(
        files,
        base.edition.ARENA,
        [
            ("    function reachGuard(i,rise,spent){", script + "    function reachGuard(i,rise,spent){"),
            (
                "          if(!step)reachGuard(i,rise,spent);",
                """          if(!step){
            reachGuard(i,rise,spent);
            followThrough(i,rise,spent,stage,prior,rd);
          }""",
            ),
        ],
    )
    root.mkdir(exist_ok=True)
    return seal(root, files)


def pairs(rows):
    # An arm is identical until an actual main action clears the guard.
    # Keep both grids for any triggering opening, even for a single changed side.
    chosen = set()
    for x in rows:
        for *_, v, paid in x["steps"]:
            if paid and v and v.get("well") and v.get("after") == 0 and v.get("enemy"):
                chosen.add((x["q"]["level"], x["q"]["seed"]))
    return chosen


def questions(key, side):
    tag, changes = ARMS[key]
    return [dict(q, well={**q["well"], **changes, "advance": True}) for q in base.questions(tag, side)]


def select(root, tag):
    chosen = set()
    for side in ("full", "ref"):
        chosen.update(pairs(load(root, side + "-" + tag)))
    return chosen


def run(root, out, n, keys):
    require(
        1 <= n <= 16
        and all(not k.resolve().is_relative_to(ROOT.resolve()) for k in (root, out))
        and set(keys) <= set(ARMS),
        "external replay",
    )
    out.mkdir(exist_ok=True)
    parent = load(root, "links")
    links = {k: build(out / "programs", root / "programs" / v).name for k, v in parent.items()}
    if not (out / "links.gz").exists():
        record(out, "links", links)
    require(load(out, "links") == links, "changed program")
    for arm in keys or ARMS:
        tag = ARMS[arm][0]
        cohort = select(root, tag)
        for side in ("full", "ref"):
            qs = [q for q in questions(arm, side) if (q["level"], q["seed"]) in cohort]
            rows = base.play(out, links, tag, side, n, qs)
            record(out, side + "-" + arm, rows)
            print(arm, side, len(rows), sum(r["delivered"] for r in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
