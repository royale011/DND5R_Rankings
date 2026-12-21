"""Reserve one slot for an unspecified emergency in the first cave fight only."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import convoy_inputs as info
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def build(work, parent):
    files = opened(parent)
    work.mkdir(exist_ok=True, parents=True)
    install(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    if(i===0&&range<=120){const rank=cast(i,'Magic Missile',1);",
                """    const keep=current==='h6'&&i===0&&range<=120&&a.prepared.has('Magic Missile')&&
      a.slots.reduce((total,n)=>total+n,0)===1&&!a.slotTurn;
    if(keep)(observed.heldSlots??=[]).push({round:frame.boundary.round,at:frame.now,name:ids[i],room:current,slots:a.slots.slice()});
    if(i===0&&range<=120&&!keep){const rank=cast(i,'Magic Missile',1);""",
            )
        ],
    )
    return seal(work, files)


def execute(source, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "physical, external")
    parent = load(source, "links")["main"]
    path = build(out / "programs", source / "programs" / parent)
    codes = {"main": path.name}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "controller drift")
    else:
        record(out, "links", codes)
    for src, lv in product(("repeat", "archive"), (2, 1)):
        name = f"{src}-{lv}-warlock-full"
        qs = info.trial.queries("full", src, "warlock", lv)
        print(name, len(qs), flush=True)
        if not (out / (name + ".gz")).exists():
            rows = info.j.stage.ed.ed.grid.play(out, codes, qs, "full", n)
            record(out, name, rows)
        rows = load(out, name)
        require(qs == [x["q"] for x in rows], "unmatched exercise")
        print(
            name,
            sum(x["delivered"] for x in rows),
            sum(bool(x["checkpoint"].get("heldSlots")) for x in rows),
            digest(rows),
            flush=True,
        )
    verify_bundle(path, path.name)


if __name__ == "__main__":
    execute(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
