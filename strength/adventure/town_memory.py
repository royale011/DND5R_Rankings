"""Hold the optional use of Arcane Recovery at the bend; charge every other action unchanged."""

import sys
from pathlib import Path

from . import town_runs as town
from .ritual_trials import load


def patch(files):
    town.change(
        files,
        "adventure/native_payments.mjs",
        [
            (
                "a.rest(r.kind==='long',labelled(dice,scope,0,id,r.kind));",
                "a.rest(r.kind==='long',labelled(dice,scope,0,id,r.kind),place==='trail-camp');",
            )
        ],
    )
    town.change(
        files,
        "runtime/standard/tier-adventure-days/trial/actors.mjs",
        [
            ("  rest(long,dice) {", "  rest(long,dice,deferStudy=false) {"),
            (
                "    if(this.p.cls==='Wizard'&&!this.used.has('recovery')){",
                "    if(this.p.cls==='Wizard'&&!deferStudy&&!this.used.has('recovery')){",
            ),
        ],
    )


def run(work, n):
    folder = work / "defer"
    codes = town.edition(work / "bend0", folder, patch)
    for label in ("aid-main", "faces-main"):
        qs = [x["q"] for x in load(work / "bend0", label)]
        town.launch(folder, folder, label, codes[label], qs, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
