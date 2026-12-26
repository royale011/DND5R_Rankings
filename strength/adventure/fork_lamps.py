"""Collect exploration receipts without changing a single primary outcome."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import fork_pause as pause
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

c = pause.c
f = c.f


def binding(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for key, h in load(parent, "links").items():
        loc = parent / "programs" / h
        verify_bundle(loc, h)
        files = opened(loc)
        f.change(
            files,
            "adventure/well_practice.mjs",
            [
                (
                    "return {q,bend:",
                    """const lamps=log.filter(e=>e.adapterId==='light'&&['payment','completion'].includes(e.type))
        .map(e=>[e.type,e.at,e.actorId]);
  return {q,lamps,bend:""",
                )
            ],
        )
        codes[key] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "observation")
    return codes


def inspect(old, observed):
    original = {k: x for k, x in observed.items() if k != "lamps"}
    require(original == old, "added receipt changed day")
    events = observed["lamps"]
    require(len(events) % 2 == 0 and events, "incomplete light")
    for payment, completion in zip(events[::2], events[1::2], strict=True):
        require(
            payment[0] == "payment" and completion == ["completion", payment[1] + 6, payment[2]],
            "unpaid casting",
        )
    t = old["bend"]
    west = old.get("firstWest") or old["west"]
    after = t.get("from-bend", t["decided"] - 6)
    valid = [e for e in events[1::2] if after + 6 <= e[1] <= west["at"] - 6 and west["at"] < e[1] + 3600]
    require(len(valid) == 1, "west needs recast")
    return valid[0]


def play(root, n):
    require(1 <= n <= 16, "workers")
    folder = root / "lamps"
    codes = binding(root / "rest", folder)
    for g in f.groups():
        if g[0] == "split":
            continue
        for group in ("aid", "faces"):
            tag = c.name(g) + "-" + group
            code = codes[group + "-" + ("main" if g[2] == "full" else str(g[3]))]
            parents = load(root / "rest", tag)
            data = c.launch(folder, tag, code, [x["q"] for x in parents], n)
            for x, y in zip(parents, data, strict=True):
                inspect(x, y)


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
