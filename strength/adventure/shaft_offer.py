"""Sensitivity to the local H6 timing proxy. A refusal or a missed response gives no bargain."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_runs as sim
from . import shaft_edition as binding
from . import shaft_revision as guarded
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
RCT = ("full", "armor", "ref")


def derive(work, parent, k):
    require(k in (1, 3), "only nearby controls")
    files = opened(parent)
    source = files[binding.ARENA]
    condition = b"den.filter(x=>x.e.hp<=0).length>=2"
    require(source.count(condition) == 2, "unmatched decision")
    files[binding.ARENA] = source.replace(condition, condition[:-1] + str(k).encode())
    work.mkdir(exist_ok=True)
    return seal(work, files)


def baseline(d, key, level):
    if key == "ref":
        return d / "refs" / load(d, "refs")[str(level)]
    return (
        d
        / ("armor" if key == "armor" else "trigger")
        / load(d, "armor" if key == "armor" else "react")["main"]
    )


def run(work, n):
    require(0 < n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    for k in (1, 3):
        for key in RCT:
            qs = guarded.questions("shelf")
            if key == "ref":
                qs = [{a: b for a, b in q.items() if a not in ("guard", "fall")} for q in qs]
            result = {}
            names = {}
            for lv in (1, 2) if key == "ref" else (0,):
                p = derive(work / "offer", baseline(work, key, lv), k)
                sub = [q for q in qs if lv == 0 or lv == q["level"]]
                for x in sim.work(p, sub, n):
                    q = x["q"]
                    result[q["level"], q["seed"], q["grid"]] = x
                verify_bundle(p, p.name)
                names[str(lv)] = p.name
            rows = [result[q["level"], q["seed"], q["grid"]] for q in qs]
            name = f"offer-{key}-{k}"
            record(work, name, {"names": names, "rows": rows})
            print(name, len(rows), sum(x["delivered"] for x in rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
