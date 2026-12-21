"""Revisit witnessed idle turns without reading outcomes to dispatch a PC."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import picket_runs as first
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def eligible(x):
    dead = set()
    for ev in x["contact"]["operation"]["log"]:
        if ev["type"] == "fallen":
            dead.add(ev["id"])
        if ev["type"] == "decide" and ev["action"] == "care" and len(dead) == 3:
            return True
    return False


def child(target, base):
    files = opened(base)
    first.I.trial.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    function second(i,rd){",
                (HERE / "picket_relief.js.inc").read_text() + "    function second(i,rd){",
            ),
            (
                "      if(action==='hold'||action==='care'){",
                """      if(action==='care'&&distribute(i,movement)){dodge(i);return true;}
      if(action==='hold'||action==='care'){""",
            ),
        ],
    )
    return seal(target, files)


def programs(home, work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external work only")
    dest = work / "programs"
    dest.mkdir(parents=True, exist_ok=True)
    codes = {k: child(dest, home / "programs" / v).name for k, v in load(home, "links").items()}
    if not (work / "links.gz").exists():
        record(work, "links", codes)
    require(load(work, "links") == codes, "wrong revision")
    return codes


def batches():
    return product(first.STYLES, first.CASES, first.I.SIDES)


def key(style, case, side):
    return f"{style}-{case}-{side}"


def run(home, work, n, partial=False):
    require(1 <= n <= 16, "physical cores")
    codes = programs(home, work)
    for label, case, side in batches():
        tag = key(label, case, side)
        if partial and not (home / (tag + ".gz")).is_file():
            continue
        if (work / (tag + ".gz")).exists():
            continue
        old = load(home, tag)
        require([x["q"] for x in old] == first.queries(side, case, label), "wrong parent")
        qs = [r["q"] for r in old if eligible(r)]
        new = first.I.j.stage.ed.ed.grid.play(work, codes, qs, side, n) if qs else []
        require([r["q"] for r in new] == qs, "changed queries")
        record(work, tag, new)
        print(
            tag,
            len(qs),
            sum(r["contact"]["operation"]["stop"] == "controlled" for r in new),
            digest(new),
            flush=True,
        )
    for v in codes.values():
        verify_bundle(work / "programs" / v, v)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "--partial" in sys.argv)
