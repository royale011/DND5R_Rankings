"""Reopen the actual H4 turn, including every injury that reaches zero HP."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import responder_passage as west
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def exposed(x):
    return bool(x.get("west") and any(r["kind"] == "injury" and r["after"] == 0 for r in x["west"]["log"]))


def programmes(previous, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(parents=True, exist_ok=True)

    def build(k):
        files = opened(previous / "programs" / k)
        needle = "      const guardSeen=lookout.e.hp>0"
        west.run.k.p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [(needle, (west.run.HERE / "responder_aid.js.inc").read_text() + needle)],
        )
        return seal(folder, files).name

    codes = {k: build(v) for k, v in load(previous, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "new aid policy")
    return codes


def play(previous, out, n):
    require(1 <= n <= 16, "physical cores")
    codes = programmes(previous, out)
    for tag, side in west.tags():
        qs = [r["q"] for r in load(previous, tag) if exposed(r)]
        if not (out / (tag + ".gz")).exists():
            changed = west.run.k.p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n) if qs else []
            record(out, tag, changed)
        data = load(out, tag)
        require([x["q"] for x in data] == qs, "missing casualty")
        print(tag, len(qs), sum(x["delivered"] for x in data), digest(data), flush=True)
    for h in codes.values():
        verify_bundle(out / "programs" / h, h)


if __name__ == "__main__":
    play(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
