"""Audit the visible footprint at issue and at the later moment of release."""

from itertools import pairwise

from .chain_catalog import require
from .fort_map import cells, ray
from .grid_policy import consistent
from .watch_trail import TRACK


def feet(mode, a, b):
    dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
    return (max(dx, dy) + (min(dx, dy) // 2 if mode == "alternating" else 0)) * 5


def range_ok(mode, a, b, size, reach):
    return any(
        feet(mode, tuple(a), c) <= reach and ray(tuple(a), c, TRACK) is not None
        for c in cells(tuple(b), size)
    )


def move(mode, path, phase, budget, cost, end):
    require(len(path) > 0 and min(phase, end) >= 0 and max(phase, end) <= 1, "missing movement")
    spent = 0
    for a, b in pairwise(path):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        consistent(max(dx, dy) == 1 and tuple(a) in TRACK and tuple(b) in TRACK, "outside map")
        spent += 5
        if dx * dy:
            consistent((a[0], b[1]) in TRACK and (b[0], a[1]) in TRACK, "rock corner")
            if mode == "alternating":
                spent += 5 * phase
                phase = 1 - phase
    consistent((spent, phase) == (cost, end) and spent <= budget, "changed approach")


def audit(mode, note):
    if "call" in note:
        _, _, origin, guards = note["call"]
        require(len(guards) == 3, "unheard order")
        consistent(
            all(range_ok(mode, origin, pos, 2 if i == 2 else 1, 60) for i, pos in enumerate(guards)),
            "call range",
        )
    for label in ("first", "prepare"):
        if label not in note:
            continue
        _, reader, _, _, budget, phase, (path, cost, end), _, _, _, _, team, _ = note[label]
        move(mode, path, phase, budget, cost, end)
        consistent(
            tuple(team[reader]) == tuple(path[0])
            and all(i == reader or range_ok(mode, path[-1], pt, 1, 10) for i, pt in enumerate(team)),
            "party not at assembly",
        )
    if "operator" not in note:
        return
    at = note["at"]
    if (walk := note["walk"]) is not None:
        budget, phase, path, cost, end = walk
        move(mode, path, phase, budget, cost, end)
        consistent(tuple(path[-1]) == tuple(at), "wrong activation")
    ids = set()
    for actor, pos, size in note["passengers"]:
        require(actor not in ids and actor in range(7) and size == (2 if actor == 6 else 1), "invalid party")
        ids.add(actor)
        consistent(range_ok(mode, at, pos, size, 10), "beyond ten feet")
    require(note["operator"] in ids and len(ids) <= 9, "unverified group")
