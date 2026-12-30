"""Cycle the three actual PCs through the same three opening squares."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import approach_post as post
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

I = post.I
CROSSES = ("wade", "scout")
STRATEGIES = ("aid", "ready")


def build(work, parent):
    files = opened(parent)
    post.main.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    const places=camp?",
                """    need(!camp&&[1,2].includes(deal.cycle),'unreviewed formation');
    party.push(...party.splice(0,deal.cycle));
    const places=camp?""",
            )
        ],
    )
    return seal(work, files)


def programs(source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    work = out / "programs"
    work.mkdir(exist_ok=True, parents=True)
    codes = {k: build(work, source / "programs" / v).name for k, v in load(source, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed formation test")
    return codes


def run(source, out, n):
    require(1 <= n <= 16, "physical workers")
    codes = programs(source, out)
    for dial, arm, side, choice in product((1, 2), CROSSES, I.SIDES, STRATEGIES):
        name = f"{dial}-{arm}-{side}-{choice}"
        qs = [dict(q, cycle=dial, response=choice) for q in post.queries(side, arm)]
        if not (out / (name + ".gz")).exists():
            rows = I.j.stage.ed.ed.grid.play(out, codes, qs, side, n)
            record(out, name, rows)
        rows = load(out, name)
        require([r["q"] for r in rows] == qs, "not the assigned rotation")
        print(
            name,
            len(rows),
            sum(any(t[1] == 0 for t in r["contact"]["end"]) for r in rows),
            digest(rows),
            flush=True,
        )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
