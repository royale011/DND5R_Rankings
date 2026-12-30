"""Independent decisions from only current enemy locations, the travelled passage and paid movement."""

from functools import lru_cache

from . import dens_grid as board
from . import grid_policy as grid
from . import placement_audit as audit
from . import threshold_pursuit as threat
from .field_profiles import require
from .validation import digest


@lru_cache(maxsize=256)
def distance(m, cell, i):
    return threat.distance(m, cell, (*board.TRACK[i][:2], 10))


def observe(m, r):
    q = r["route"]
    start = q["join"]["at"]
    for t, origin, stop, _, cap in q["turns"]:
        if stop < 18 or stop <= origin or cap != 120 or origin >= 35:
            continue
        cells = [[5 * x, 5 * y, 0] for x, y in board.MAP["sentries"]]
        for e in q["watch"]:
            if e["round"] * 6 + start >= t:
                break
            cells[e["k"]] = e.get("close", e.get("trail") or {}).get(
                "cells", [e["from"]]
            )[-1]
        for n, (i, at, _, _, phase, paid) in enumerate(q["legs"]):
            left = cap - paid
            if at != t or not (18 <= i < 35 and 5 <= left <= 30):
                continue
            visible = [p for p in cells if distance(m, tuple(p), i) <= 120]

            def danger(index, visible=visible):
                return any(distance(m, tuple(p), index) <= 10 for p in visible)

            if danger(i) or not danger(i + 1):
                continue
            end = i
            spare = left
            while end < 35:
                cost, phase = board.price(
                    m,
                    (*board.TRACK[end][:2], 10),
                    (*board.TRACK[end + 1][:2], 10),
                    phase,
                )
                if cost > spare:
                    break
                spare -= cost
                end += 1
            if end in (i, 35) or not danger(end):
                continue
            moment = {"at": t, "i": i, "end": end, "left": left, "visible": visible}
            pre = digest(
                [
                    audit.cause(r, True),
                    q["legs"][: n + 1],
                    [x for x in q["watch"] if x["round"] * 6 + start < t],
                    [x for x in q["deep"]["records"] if x["at"] <= t],
                ]
            )
            return moment, pre
    return None, None


def facts(r):
    q = r["route"]
    return {
        "hold": int(bool(q.get("spacing"))),
        "at": q["at"],
        "end": q["outcome"],
        "strikes": sum(
            len(x["melee"]["attacks"]) for x in q["watch"] if x.get("melee")
        ),
        "reachBank": int(any(row[2] == 45 for row in q["turns"]) and q["hp"] > 0),
        "stopped": int(q["outcome"] == "outside-cover"),
        "installed": int(r["carrierTest"]["installed"]),
        "down": int(not r["final"][0]["hp"]),
        "uses": q["before"]["wild"] - r["final"][0]["wild"],
    }


def verify(k, j, r, original, pressure=False):
    q = r["route"]
    arm = k[-1]
    audit.grade("moon", (*k[:-1], "in"), j, r)
    moment, pre = observe(k[0], r)
    require(
        j[-1]["world"]["situation"]["space"] == (arm == "pace")
        and (moment, pre) == original,
        "changed before arrival",
    )
    expected = moment if arm == "pace" else None
    grid.consistent(q["spacing"] == expected, "foresight or lost threat")
    if expected:
        (row,) = [t for t in q["turns"] if t[0] == moment["at"]]
        grid.consistent(
            row[2] == moment["i"] and row[3] + moment["left"] == row[4],
            "wrong stopping distance",
        )
    require(
        sum("close" in x for x in q["watch"]) == int(pressure), "unexpected pursuit"
    )
    return facts(r)
