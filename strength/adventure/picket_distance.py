"""A one-encounter sensitivity check. Never splice these runs into a rated day."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import picket_shade as lamp
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = lamp.p
PLANS = {"answer": "open", "covered": "shade"}


def batches():
    return product(PLANS, lamp.early.LOCATIONS, p.I.SIDES)


def opposite(grid):
    require(grid in p.I.MODES, "invalid mode")
    return next(k for k in p.I.MODES if k != grid)


def select(name, place, team):
    f = lamp.select if name == "covered" else lamp.early.select
    return [dict(q, measure=opposite(q["grid"])) for q in f(name, place, team)]


def codes(root, source, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    base = root / source
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)

    def bind(address):
        files = opened(base / "programs" / address)
        p.I.trial.ed.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "const shotDistance=(a,b)=>distance(a.map(v=>5*v),b.map(v=>5*v));",
                    "const shotDistance=(a,b)=>board.range(deal.measure,a,b);",
                ),
                (
                    "const dist=(a,b)=>board.range(deal.grid,a,b);",
                    "const dist=(a,b)=>board.range(deal.measure,a,b);",
                ),
                (
                    "return board.walk({grid:deal.grid,start,budget",
                    "return board.walk({grid:deal.measure,start,budget",
                ),
            ],
        )
        script = (
            files["adventure/ambush_turns.mjs"]
            .decode()
            .split("function watch(which,zone,now,positions){", 1)[1]
            .split("function open(which,zone,now,positions){", 1)[0]
        )
        require("deal.grid" not in script and script.count("deal.measure") == 3, "unconverted reach")
        return seal(dest, files).name

    result = {k: bind(v) for k, v in load(base, "links").items()}
    name = "links-" + source
    if not (out / (name + ".gz")).exists():
        record(out, name, result)
    require(load(out, name) == result, "different diagnostic")
    return result


def run(root, out, n):
    require(1 <= n <= 16, "physical")
    links = {k: codes(root, k, out) for k in PLANS.values()}
    for name, place, team in batches():
        key = f"{name}-{place}-{team}"
        qs = select(name, place, team)
        if not (out / (key + ".gz")).exists():
            result = p.I.j.stage.ed.ed.grid.play(out, links[PLANS[name]], qs, team, n)
            record(out, key, result)
        data = load(out, key)
        require([r["q"] for r in data] == qs, "wrong inputs")
        print(key, len(data), digest(data), flush=True)
    for prog in links.values():
        for address in prog.values():
            verify_bundle(out / "programs" / address, address)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
