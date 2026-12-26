"""A final HP snapshot cannot tell us when a square became vacant."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import kennel_runs as runs
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest


def binding(root, dest):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = dest / "programs"
    folder.mkdir(parents=True, exist_ok=True)

    def build(k):
        files = opened(root / "programs" / k)
        runs.p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "        note.end=orders();",
                    """        note.end=orders();
        for(const t of note.end.players)if(t.dead){
          note.fatal??={};
          note.fatal[t.id]??={round:frame.boundary.round,at:frame.now,order:frame.boundary.ordinal??null,
            index:note.log.length,point:t.point};
        }""",
                )
            ],
        )
        return seal(folder, files).name

    return {k: build(v) for k, v in load(root, "links").items()}


def affected(rows):
    return [r for r in rows if any(t["dead"] for t in r["contact"]["operation"]["end"]["players"])]


def check(original, changed):
    op = changed["contact"]["operation"]
    clocks = op["fatal"]
    require({r["id"] for r in op["end"]["players"] if r["dead"]} == set(clocks), "missing fatality")
    old = {
        **changed,
        "contact": {**changed["contact"], "operation": {k: v for k, v in op.items() if k != "fatal"}},
    }
    require(old == original, "observing life changed play")
    for id, s in clocks.items():
        require(
            s["index"] > 0
            and s["point"] == next(x["point"] for x in op["end"]["players"] if x["id"] == id)
            and op["log"][s["index"] - 1]["at"] <= s["at"]
            and all(e.get("id") != id or e["type"] != "move" for e in op["log"][s["index"] :]),
            "wrong time of death",
        )
    return clocks


def run(root, out, n):
    codes = binding(root, out)
    require(1 <= n <= 16, "workers")
    result = {}
    for arm, case, side in runs.groups():
        key = f"{arm}-{case}-{side}"
        rows = affected(load(root, key))
        if not rows:
            continue
        receipt = runs.p.I.j.stage.ed.ed.grid.play(out, codes, [x["q"] for x in rows], side, n)
        for original, current in zip(rows, receipt, strict=True):
            check(original, current)
            result[digest(original)] = current
    record(out, "life", {"versions": codes, "rows": result})
    print(len(result), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
