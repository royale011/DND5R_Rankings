"""Continue the same optional one-slot reserve as far as the west passage."""

import sys
from pathlib import Path

from . import scout_reserve as first
from . import scout_runs as run
from .ritual_trials import load


def patch(files):
    first.patch(files)
    run.change(
        files,
        run.TURNS,
        [
            (
                "const missile=p.cls==='Wizard'&&range<=120&&cast(i,'Magic Missile',1);",
                "const missile=p.cls==='Wizard'&&range<=120&&a.slots[0]>1&&cast(i,'Magic Missile',1);",
            )
        ],
    )


def inputs(rows):
    return [dict(x["q"], keepWest=True) for x in rows]


def launch(work, n):
    where = work / "carry/together"
    codes = run.old.edition(work / "whole/together", where, patch)
    qs = inputs(load(work / "reserve/together", "aid-main"))
    xs = run.old.launch(where, where, "aid-main", codes["aid-main"], qs, n)
    for phase, questions in run.faces(xs).items():
        tag = phase + "-main"
        if questions:
            run.old.launch(where, where, tag, codes[tag], questions, n)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), int(sys.argv[2]))
