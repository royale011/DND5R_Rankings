"""A local resource control after the team returns together. No vote on the score."""

import sys
from pathlib import Path

from . import scout_cover as cover
from . import scout_runs as run
from . import scout_timing as timing
from .ritual_trials import load


def patch(files):
    cover.patch(files)
    run.change(
        files,
        run.TURNS,
        [
            (
                "const missile=p.cls==='Wizard'&&d<=120&&cast(i,'Magic Missile',1);",
                "const missile=p.cls==='Wizard'&&d<=120&&(!fresh||a.slots[0]>1)&&cast(i,'Magic Missile',1);",
            )
        ],
    )


def inputs(rows):
    return [
        dict(x["q"], recon="quiet", arcs="post", keepOne=True)
        for x in rows
        if x["q"]["level"] == 2
        and x["survey"]["outcome"] == "immediate"
        and timing.measurements(x)["readyThree"]
    ]


def launch(work, n):
    base = work / "whole/together"
    target = work / "reserve/together"
    codes = run.old.edition(base, target, patch)
    qs = inputs(load(work / "strict/together", "aid-main"))
    rows = run.old.launch(target, target, "aid-main", codes["aid-main"], qs, n)
    for phase, questions in run.faces(rows).items():
        tag = phase + "-main"
        if questions:
            run.old.launch(target, target, tag, codes[tag], questions, n)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), int(sys.argv[2]))
