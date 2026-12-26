"""Equal recovery control: tether the cart, keep watches, advance in daylight."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import wagon_return as retreat
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record

trial = retreat.trial


def build(dest, parent):
    files = opened(parent)
    dest.mkdir(exist_ok=True)
    install(
        files,
        trial.ed.DAY,
        [
            ("{processCaptive,wild,order:plan.order", "{processCaptive,wild,overnight,order:plan.order"),
            (
                "if(rest&&p.order==='pursue'){p.restStart();p.wait(p.now()+H);p.restFinish();retrieve();}",
                """if(rest&&p.order==='pursue'){p.overnight('junction');retrieve();}""",
            ),
        ],
    )
    return seal(dest, files)


def cases(side):
    return [trial.query(q, "unled") for q in trial.TRIAL.inputs(side)]


def run(parent, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external cache only")
    out.mkdir(exist_ok=True)
    codes = {
        k: build(out / "programs", parent / "programs" / v).name for k, v in load(parent, "links").items()
    }
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "different camp")
    else:
        record(out, "links", codes)
    for side in trial.SIDES:
        if (out / (side + ".gz")).exists():
            continue
        print(side, flush=True)
        raw = trial.ed.ed.grid.play(out, codes, cases(side), side, n)
        record(out, side, raw)
        print(side, len(raw), sum(x["delivered"] for x in raw), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
