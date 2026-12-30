"""Apply the declared agreement before any of the outcomes, in both parties."""

import sys
from pathlib import Path

from . import signal_trials as trials
from .live_pilot import sha
from .validation import digest


def schedule(src):
    for m, uid, native, rows in trials.schedule(src):
        group = []
        for first in (316412001, 326412001):
            for seed in range(first, first + 32):
                for team in ("fixed", "mixed"):
                    for seat in ("Druid", trials.crew.staff.MOON):
                        for plan in (
                            ("survey", "quiet")
                            if team == "fixed"
                            else ("plain", "aura")
                        ):
                            req = trials.request(
                                rows[0][-1], seat, plan, team, "usual", seed, "code"
                            )
                            group.append((seat, plan, "code", team, "usual", req))
        yield m, uid, native, group


def protocol():
    return {
        "rescue": digest(trials.protocol()),
        "script": sha(Path(__file__).read_bytes()),
    }


if __name__ == "__main__":
    trials.cli(sys.modules[__name__])
