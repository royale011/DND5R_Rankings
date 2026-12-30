"""What a second stall establishes. Count a continuous return route up to new opposition."""

import itertools

from . import (
    grid_policy,
    museum_path,
    night_watch,
)
from . import museum_lane as lane
from . import night_grid as room
from .chain_catalog import require


def via_stair(mode):
    """Reverse only the mapped E aisle and vent, not a previously settled escape."""
    alt = mode == "alternating"
    inside = [lane.INSIDE]
    for e in lane.roof(False):
        inside.append(e.to)
        if e.to == room.STAIR:
            break
    path = (room.WC, *reversed(inside))
    require(
        path[: len(room.HALL) + 1] == (room.WC, *reversed(room.HALL))
        and path[-1] == lane.INSIDE
        and lane.VENT in path,
        "no stair connection",
    )
    result = []
    for tight in (False, True):
        total = 0
        odd = False
        for i, (a, b) in enumerate(itertools.pairwise(path)):
            delta, next_odd = lane.next_cost(a, b, odd, alt)
            factor = 2 if a[2] != b[2] else (2 + int(tight)) if b == lane.VENT else 1
            width = delta * factor
            total += width
            odd = next_odd
            # Every visited segment has a legal endpoint. Touching the alarmed
            # V12-V13 door is not required when using the vent.
            threats = []
            leaves = []
            for g in ("V12-1", "V12-2"):
                pos = night_watch.START[g]
                if lane.span(pos, b, alt) <= 5:
                    threats.append(g)
                if lane.span(pos, a, alt) <= 5 < lane.span(pos, b, alt):
                    leaves.append(g)
            grid_policy.consistent(
                max(abs(x - y) for x, y in zip(a, b, strict=True)) == 1
                and lane.span(b, lane.GRAND, alt) > 5
                and b != lane.DISPLAY
                and b[:2] not in museum_path.TABLES,
                "broken fallback",
            )
            result.append(
                {
                    "mode": mode,
                    "tight": int(tight),
                    "index": i,
                    "x": b[0],
                    "y": b[1],
                    "z": b[2],
                    "feet": width,
                    "total": total,
                    "corner": int(b == room.TURN),
                    "entry": int(b == lane.VENT),
                    "moveBy": "climb"
                    if a[2] != b[2]
                    else "squeeze"
                    if b == lane.VENT
                    else "walk",
                    "near": " ".join(threats),
                    "leave": " ".join(leaves),
                }
            )
    return result


def audit(mode, tag, rows):
    a = mode == "alternating"
    for tight in (0, 1):
        path = [e for e in rows if e["tight"] == tight]
        start = next(e for e in path if e["corner"])
        opening = next(e for e in path if e["entry"])
        grid_policy.consistent(
            start["total"] == room.cost((room.WC, *reversed(room.HALL)), a)
            and opening["total"] - start["total"] == 35 + 20 + 10 + 5 * tight
            and path[-1]["total"] - start["total"] > 60
            and [(e["x"], e["y"]) for e in path if e["near"]][:1] == [(-1, 1)],
            "new encounter before re-entry",
        )
