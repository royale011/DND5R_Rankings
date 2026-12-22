"""Spot replay: can an explicit early commitment reuse a strict contact result?"""

import sys
from collections import Counter
from pathlib import Path

from . import scout_cover as cover
from . import scout_options as options
from . import scout_runs as run
from . import scout_timing as timing
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest


def patch(files):
    cover.patch(files)
    run.change(
        files,
        run.BOOK,
        [
            (
                "    if(incident.seen)return contact('outbound',incident,corner);",
                """    // Choose before learning whether any guard made the opposed check.
    if(litPlan&&help&&crew.length===3&&observation.length===3&&crew.every(m=>2*m.hp>m.max&&m.ranged)){
      status.plan='commit';
    }
    if(incident.seen)return contact('outbound',incident,corner);""",
            )
        ],
    )


def examine(work, n=1):
    for parent, slot in options.GROUPS[:3]:
        base = options.folder(work, parent)
        tag = "aid-" + slot
        corrected = work / "arcs" / "strict" / parent
        by_id = (
            {cover.proof.identity(x): x for x in load(corrected, tag)}
            if (corrected / (tag + ".gz")).exists()
            else {}
        )
        chosen = []
        count = Counter()
        for orig in load(work / "strict" / parent, tag):
            x = by_id.get(cover.proof.identity(orig), orig)
            q = x["q"]
            k = q["level"], q["grid"]
            if count[k] == 2 or not timing.measurements(x)["readyThree"]:
                continue
            count[k] += 1
            chosen.append(x)
        require(len(chosen) == (8 if slot == "main" else 4), "missing level or grid")
        where = work / "voluntary" / parent
        code = run.old.edition(base, where, patch)[tag]
        inputs = [dict(x["q"], recon="voluntary", arcs="post") for x in chosen]
        rows = run.old.launch(where, where, tag, code, inputs, n)
        for x, y, q in zip(chosen, rows, inputs, strict=True):
            require(
                x["survey"]["outcome"] == "immediate"
                and x["survey"]["plan"] == "signal-back"
                and not x["survey"]["disengage"],
                "wrong arm",
            )
            expected = dict(
                x, q=q, survey=dict(x["survey"], plan="commit", outcome="chosen")
            )
            require(y == expected, "changed voluntary outcome")
            yield {
                "level": q["level"],
                "grid": q["grid"],
                "seed": q["seed"],
                "side": cover.proof.place(slot),
                "program": code,
                "base": digest(x),
                "receipt": digest(y),
            }


if __name__ == "__main__":
    print(len(list(examine(Path(sys.argv[1]), int(sys.argv[2])))))
