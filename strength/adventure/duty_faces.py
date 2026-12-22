"""Complement the new visit's d4. The departure remains unchanged."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import duty_return as visit
from . import responder_verify as v
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = visit.f


def binding(root, dst):
    require(not dst.resolve().is_relative_to(ROOT.resolve()), "external")
    target = dst / "programs"
    target.mkdir(exist_ok=True, parents=True)
    codes = {}
    for tag, key in load(root / "second", "links").items():
        src = root / "second" / "programs" / key
        verify_bundle(src, key)
        files = opened(src)
        f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "relief.asked=dice(4,'H3','investigators');",
                    """relief.rolled=dice(4,'H3','investigators');
      need(nextVisit&&deal.face!==relief.rolled&&[1,2,3,4].includes(deal.face),'invalid complement');
      relief.asked=deal.face;""",
                )
            ],
        )
        codes[tag] = seal(target, files).name
    if not (dst / "links.gz").exists():
        record(dst, "links", codes)
    require(load(dst, "links") == codes, "different die")
    return codes


def queries(rows):
    return [
        dict(x["q"], face=n)
        for x in rows
        if v.wave(x)["asked"]
        for n in range(1, 5)
        if n != v.wave(x)["asked"]
    ]


def run(root, n):
    require(1 <= n <= 16, "workers")
    dest = root / "more"
    codes = binding(root, dest)
    for tag, s, l, key, old in visit.tasks(root):
        q = queries(load(root / "second", tag))
        data = visit.back.courier.c.launch(dest, tag, codes[key], q, n)
        print(tag, len(data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
