"""Same team and known injuries. Test spending movement to restore a sight line."""

import sys
from pathlib import Path

from . import road_edition as ed
from . import road_medic
from . import road_trials as trials

SCRIPT = "clinic"


def subjects():
    for entry in trials.originals():
        q = entry["q"]
        if q["seed"] not in (27122304, 28122304):
            continue
        for response in (
            ["sidestep"] if entry["summary"]["receipt"] else ["sidestep", "exposed"]
        ):
            yield trials.fresh(q, "briefed" if "map" in q else "unknown") | {
                "heal": response
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = road_medic.build(root, ed.program(root, ed.source(root)))
    cases = sorted(subjects(), key=lambda s: s["heal"] != "exposed")
    trials.execute(root, int(sys.argv[2]), code, SCRIPT, "clinic", cases)
