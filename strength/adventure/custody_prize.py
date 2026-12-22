"""Optional post-collapse reactions. A guard sees a body, not its future turn."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_pool as pool
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c, f = pool.c, pool.f
PLANS = ("guard", "take", "secure")


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(root / "pool", "links").items():
        loc = root / "pool" / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "    const reactionRule=",
                    (f.HERE / "custody_prize.js.inc").read_text()
                    + "    const reactionRule=",
                ),
                (
                    "      if(wave&&recallPack(orderSeats[h],false))return true;",
                    """      if(wave&&recallPack(orderSeats[h],false))return true;
      if(recoverPrize(orderSeats[h]))return true;""",
                ),
                (
                    "        log('fallen',{id:t.id});noteFall(t);",
                    "        log('fallen',{id:t.id});losePrize(t);noteFall(t);",
                ),
                (
                    "      if(answerThreat(i,rd)||seekThreat",
                    "      if(reachWithBlade(i,rd,movement))return true;\n      if(answerThreat(i,rd)||seekThreat",
                ),
            ],
        )
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed guard")
    return codes


def inputs(root, key):
    return [x for x in load(root / "pool", key) if pool.paired(x)]


def requests(samples):
    return [dict(x["q"], ground=g) for x in samples for g in PLANS]


def run(root, n, probe):
    out = root / ("loot" if probe else "guard")
    codes = bind(root, out)
    for key in sorted(codes):
        if probe and key != "aid-2":
            continue
        base = inputs(root, key)
        if probe:
            base = [x for x in base if x["delivered"]]
        qs = requests(base)
        if qs:
            c.launch(out, key, codes[key], qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
