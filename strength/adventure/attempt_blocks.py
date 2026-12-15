"""Four additional panels with the same four PCs, not four new scenarios."""

import argparse
from pathlib import Path

from . import grid_policy as grid
from . import joined_prep as prep
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest

STARTS = (76429001, 78571001, 80713001, 82855001)
COUNT = 64
ARMS = ("plain", "swift")
scripts = prep.scripts


def schedule():
    sample = {}
    for q in prep.schedule():
        if q["variant"] in ARMS:
            sample.setdefault((q["mode"], q["control"], q["variant"]), q)
    require(len(sample) == len(grid.MODES) * 2 * len(ARMS), "incomplete templates")
    for start in STARTS:
        for seed in range(start, start + COUNT):
            for q in sample.values():
                yield {**q, "seed": seed}


def label():
    return {
        "source": prep.label(),
        "code": sha((HERE / "attempt_blocks.py").read_bytes()),
        "rankEligible": False,
        "records": digest(list(schedule())),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    prep.engine.runner.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(),
        scripts(),
        prep.build,
        schedule,
        prep.engine.base.parent.key,
    )
