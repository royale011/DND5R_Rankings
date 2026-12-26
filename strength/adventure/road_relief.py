"""Probe agreed relief only on matched departures and keep noisy doors separate."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_rejoin
from . import road_trials as trials

SCRIPT = "relief"


def subjects():
    for entry in trials.originals():
        q = entry["q"]
        if entry["summary"]["receipt"] or "map" not in q:
            continue
        for style in ["quiet", "loud"]:
            yield trials.fresh(q, "briefed") | {"latch": style}


def run(root, n):
    code = road_rejoin.build(root, ed.program(root, ed.source(root)))
    trials.execute(root, n, code, SCRIPT, "relief", subjects())


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
