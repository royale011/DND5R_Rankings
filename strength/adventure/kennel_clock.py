"""Finish the two-round clock for contact initiated in rounds 19 or 20."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import kennel_exact as ex
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest


def late(x):
    a = ex.pack(x)["alarm"]
    return a is not None and ex.pack(x)["arrival"] is None and a["rd"] in (19, 20)


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    target = out / "programs"
    target.mkdir(parents=True, exist_ok=True)

    def extend(code):
        files = opened(parent / "programs" / code)
        ex.scene.p.I.trial.ed.change(
            files, "adventure/ambush_turns.mjs", [("    const limit=20;", "    const limit=22;")]
        )
        return seal(target, files).name

    result = {k: extend(v) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", result)
    require(result == load(out, "links"), "clock changed")
    return result


def originals(root, side):
    return [
        x
        for a, g in product(ex.ARMS, ("none", "loosen", "break"))
        for x in load(root, ex.key(a, side, g))
        if late(x)
    ]


def proof(x, y):
    old, new = ex.op(x), ex.op(y)
    require(
        late(x)
        and x["q"] == y["q"]
        and new["pack"]["arrival"]
        and old["log"] == new["log"][: len(old["log"])]
        and old["pack"]["turns"] == new["pack"]["turns"][: len(old["pack"]["turns"])]
        and x["spent"] == y["spent"][: len(x["spent"])],
        "early turns differ",
    )


def run(root, n):
    out = root / "clock"
    codes = programmes(root / "watch", out)
    require(1 <= n <= 16, "physical")
    for side in ex.scene.p.I.SIDES:
        before = originals(root / "exact", side)
        qs = [r["q"] for r in before]
        if not (out / (side + ".gz")).exists():
            record(out, side, ex.play(out, codes, qs, side, n))
        changed = load(out, side)
        for a, b in zip(before, changed, strict=True):
            proof(a, b)
        print(side, len(changed), digest(changed), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
