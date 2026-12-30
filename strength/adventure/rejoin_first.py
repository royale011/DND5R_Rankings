"""Give verbal guidance the first available opportunity before paying a slot.

This is a paired strategy, without a second benefit for two sources of advantage.
"""

import sys
from pathlib import Path

from . import rejoin
from . import rejoin_coach as coach
from .validation import digest


def driver():
    s = coach.driver()
    start = s.index(" if(!phase.stop&&kind!=='solo'){")
    advice = s.index(" if(!phase.stop&&!phase.support&&id===W")
    after = s.index(" if(!phase.aided&&!phase.stop", advice)
    paid = s[start:advice].replace(
        "!phase.stop&&kind", "!phase.stop&&!phase.aided&&kind"
    )
    return s[:start] + s[advice:after] + paid + s[after:]


def cases(records):
    for v in records.values():
        yield v["q"] | {
            "white": "fight",
            "passKey": True,
            "quietClock": False,
            "breathe": False,
            "castSelf": False,
            "coach": True,
            "first": True,
        }


def build(root):
    return coach.build(root)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen()))
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "cooperate", jobs)
