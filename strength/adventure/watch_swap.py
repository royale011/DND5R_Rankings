"""Same position, initiative ticket and companions apart from the declared substitutions."""

import json
import sys
from pathlib import Path

from . import watch_panels as panels
from . import watch_teams as teams
from .fort_trials import SIGNATURE, load
from .landro_return import Stream
from .station_trials import dispatch
from .watch_join import fields

SLOTS = (("Fighter", "Monk"), ("Cleric", "Paladin"), ("Wizard", "Bard"))
BATCHES = (849317, 849323)
SIZE = 96
METRICS = (
    "court",
    "roof",
    "opened",
    "selfUp",
    "standing",
    "heals",
    "fired",
    "firstLoss",
    "feet",
    "window",
    "slots",
    "stun",
    "norUp",
)
CASES = ("mountain", "openRush")


def roster(mask):
    return tuple(t[(mask >> i) & 1] for i, t in enumerate(SLOTS))


def schedule(batch):
    for j in range(SIZE):
        if j % 24 == 0:
            orders = panels.cycle(teams.POSITIONS, batch, f"swap/{j}")
        yield 10000 * batch + j, orders[j % 24]


def one(seed, order, maps, options):
    stream = Stream(seed)
    data = {}
    for mask in range(8):
        for who in teams.OPTIONS:
            roles = (who, *roster(mask))
            crew = tuple(stream.hand(options[roles[ix]], j) for j, ix in enumerate(order))
            for mode, panel in maps.items():
                previous = None
                for tag in CASES:
                    if tag == "openRush" and previous["seen"] == previous["feet"]:
                        # Same state and same rules after the actual commitment.
                        row = previous
                    else:
                        row, _ = panels.resolve(crew, seed, mode, panel, order.index(0), tag)
                    previous = row
                    data.setdefault(mode + "/" + tag, []).append([row[k] for k in METRICS])
    return seed, order, data


def work(args):
    *paths, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    options = teams.choices(load(paths, SIGNATURE))
    maps, _ = fields()
    jobs = [p for b in BATCHES for p in schedule(b)]
    result = [one(*plan, maps, options) for plan in jobs[i::n]]
    (out / f"{i}.json").write_text(json.dumps(result), encoding="utf8")


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("watch_swap", sys.argv[1:-1], int(sys.argv[-1]))
