"""Continue the two-ally stalemate. Score only subsequent actual deliveries."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_run as core
from . import duty_sight as previous
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

f = core.f
c = core.c


def bind(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(parents=True, exist_ok=True)
    codes = {}
    for tag, code in load(parent / "sight", "links").items():
        loc = parent / "sight" / "programs" / code
        verify_bundle(loc, code)
        files = opened(loc)
        core.patch(files)
        f.change(
            files,
            "adventure/ambush.mjs",
            [("    retrieve(false);\n    if(p.", "    retrieve(true);\n    if(p.")],
        )
        f.change(
            files,
            "adventure/picket_board.mjs",
            [
                (
                    "function adjacent(p,q){",
                    "export const touch=(a,b)=>adjacent(a,b);\nfunction adjacent(p,q){",
                )
            ],
        )
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    function distribute(i,budget){",
                    (f.HERE / "custody_bank.js.inc").read_text()
                    + "    function distribute(i,budget){",
                ),
                (
                    "      if(action==='care'&&distribute",
                    "      if(action==='care'&&bankCare(i,rd,movement))return true;\n      if(action==='care'&&distribute",
                ),
            ],
        )
        codes[tag] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed extraction")
    return codes


def runs(home, old):
    for tag, g, k, prior in previous.tasks(home):
        if not prior:
            continue
        recorded = load(old / "sight", tag)
        require([x["q"] for x in prior] == [x["q"] for x in recorded], "changed source")
        yield tag, g, k, recorded


def run(home, old, out, n):
    require(1 <= n <= 16, "physical")
    codes = bind(old, out)
    for tag, g, key, records in runs(home, old):
        qs = [dict(x["q"], custody="quiet") for x in records]
        rows = c.launch(out, tag, codes[key], qs, n)
        for x, y in zip(records, rows, strict=True):
            was = c.v.op(x)
            now = dict(c.v.op(y))
            changed = now.pop("extract")
            now.pop("interruptions")
            if not changed:
                require(was == now, "changed without approaching")
            else:
                end = changed[0]["prefix"]
                require(
                    was["log"][:end] == now["log"][:end] and len(was["log"]) >= end,
                    "changed entry",
                )
        print(
            tag,
            "approach",
            sum(bool(c.v.op(x)["extract"]) for x in rows),
            digest(rows),
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
