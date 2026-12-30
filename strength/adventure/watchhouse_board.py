"""1C. Deploy the actual responders to separate squares. No one reads the planned exit."""

import itertools
from functools import lru_cache

from . import grid_policy as grid
from . import night_contact as call
from . import night_grid as g
from . import night_watch as watch
from .chain_catalog import require

NORTH = (-2, -1, 0)
SOUTH = (-3, 6, 0)
NAMES = {"post": "V8-1", "corner": "V11-1", "tail": "V12-1"}


@lru_cache(None)
def march(k, stop, alt):
    line = watch.route(k, True)
    last = line.index(stop)
    turns = []
    for a, b, _, _ in watch.moves(k, True, alt):
        end = min(b, last)
        path = line[a : end + 1]
        doors = sum(pair in watch.DOORS for pair in itertools.pairwise(path))
        feet = g.cost(path, alt)
        require(
            doors <= 2 and 0 < feet <= (30 if doors == 2 else 60),
            "overdrawn deployment",
        )
        turns.append(
            (path, feet, "open" if doors == 2 else "dash" if feet > 30 else "free")
        )
        if end == last:
            break
    return tuple(turns)


def assignment(seed, n, alt, post, delay):
    # More calls can complete the assignment but cannot put a guard on the board before its turn.
    unit = call.response(seed, n, alt, rounds=12)
    result = {}
    for r in unit["staff"]:
        key = r["guard"]
        if key not in ("V11-1", "V8-1", "V1-1"):
            continue
        stop = (
            g.BASE
            if key == "V1-1"
            else NORTH
            if key == "V11-1"
            else g.POST
            if post
            else SOUTH
        )
        shifts = march(key, stop, alt)
        first = r["first"] + (delay if key == "V11-1" else 0)
        result[key] = {
            "wave": r["wave"],
            "first": first,
            "arrive": 7506 + 6 * (first + len(shifts) - 1),
            "stop": stop,
            "paid": shifts,
        }
    if post:
        require(post == "V8-1" and result[post]["stop"] == g.POST, "unassigned post")
    return result


def audit(mode, k, path):
    watch.mode_check(mode, k, path)
    alt = mode == "alternating"
    shifts = march(k[0], k[1], alt)
    grid.consistent(sum(x[1] for x in shifts) == g.cost(path, alt), "deployment drift")
    grid.consistent(path[0] == watch.START[k[0]] and path[-1] == k[1], "teleport")


def paths(alt):
    return {
        (name, stop): watch.route(name)[: watch.route(name).index(stop) + 1]
        for name, stop in [
            ("V1-1", g.BASE),
            ("V11-1", NORTH),
            ("V8-1", g.POST),
            ("V8-1", SOUTH),
        ]
    }


def check_grid():
    return grid.choose({m: paths(i == 1) for i, m in enumerate(grid.MODES)}, audit)
