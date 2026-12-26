"""Check identical four-person executions, including every draw and handoff."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import convoy_inputs as info
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest


def check(clock, hold, route_dir, dest, workers):
    require(
        not dest.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16, "physical, external only"
    )
    dest.mkdir(parents=True, exist_ok=True)
    codes = info.trial.programs(clock, route_dir)
    meta = info.prior.public()
    results = {}
    for side in info.SIDES:
        name = "pursue-" + side
        originals = load(hold, name)
        require(meta["raw"][name] == [len(originals), digest(originals)], "unverified comparison")
        selected = [
            x for x in originals if any(0 <= x["q"]["seed"] - start < 8 for start in info.BLOCKS["repeat"])
        ]
        qs = [t["q"] for t in selected]
        require(len(qs) == 64 and all("driver" not in q for q in qs), "control roster")
        if (dest / (side + ".gz")).exists():
            actual = load(dest, side)
        else:
            actual = info.j.stage.ed.ed.grid.play(route_dir, codes, qs, side, workers)
            record(dest, side, actual)
        for old, x in zip(selected, actual, strict=True):
            require(
                old == x,
                "changed joint execution " + str((info.a.addr(x), [k for k in old if x[k] != old[k]])),
            )
        results[side] = [len(actual), digest(actual)]
        print(side, results[side], flush=True)
    return results


if __name__ == "__main__":
    check(*(Path(p) for p in sys.argv[1:5]), int(sys.argv[5]))
