"""Change only a cry actually made. Re-execute every exposed opening in the control panel."""

import argparse
import json
from pathlib import Path

from . import cavern_factor as factor
from . import cavern_trial as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode

ROSTER = HERE / "cavern_calls.json"


def selected(rows):
    # Only calls not already covered by the full twelve-control panel.
    keys = {}
    for m, j, r in rows:
        k = trial.base.identity(m, j)
        if r["route"]["deep"]["call"] and not factor.panel(j):
            require(k not in keys, "duplicate cry")
            keys[k] = ["quiet"]
    return keys


def keys():
    data = json.loads(ROSTER.read_bytes())
    values = {tuple(k): ["quiet"] for k in data}
    require(sorted(values) == list(map(tuple, data)) and values, "invalid call roster")
    return values


def schedule():
    return trial.schedule(keys())


def plan():
    return {"version": digest(trial.protocol()), "jobs": digest(sorted(keys().items()))}


def from_primary(path):
    from . import cavern_archive as archive

    table = archive.read(path, "ordinary")
    return selected((m, j, r) for m, _, j, r in archive.restore(table, "ordinary"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("ordinary", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--plan", action="store_true")
    a = p.parse_args()
    actual = from_primary(a.ordinary.resolve())
    if a.plan:
        require(
            not a.out.exists() and not a.out.resolve().is_relative_to(ROOT),
            "external roster",
        )
        write(a.out, encode(sorted(actual)))
        print("new control", len(actual))
    else:
        require(actual == keys(), "changed interventions")
        trial.run(a.src.resolve(), a.out.resolve(), a.workers, actual)
