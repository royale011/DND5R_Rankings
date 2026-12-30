"""Complete the short-then-long control for both teams, including the side that chose otherwise."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import junction_runs as study
from .chain_catalog import require
from .ritual_trials import load, record


def remaining(root, side):
    full = load(root / "probe", side)
    finished = load(root / "regroup", side)
    require([x["q"] for x in finished] == study.cases(side, "regroup", full), "wrong subset")
    known = {study.run.TRIAL.addr(x) for x in finished}
    return [
        study.run.query(x["q"], "unled") for x in full if x["won"] and study.run.TRIAL.addr(x) not in known
    ]


def run(root, n):
    require(not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external only")
    base = root / "regroup"
    for side in study.run.SIDES:
        qs = remaining(root, side)
        print(side, len(qs), flush=True)
        if not (base / ("extra-" + side + ".gz")).exists():
            record(base, "extra-" + side, study.ed.ed.grid.play(base, load(base, "links"), qs, side, n))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
