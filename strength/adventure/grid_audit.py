"""Independent integer reconstruction of travel, the observer and the player's notes."""

import ast
import hashlib
import itertools
import json
import re
from functools import lru_cache

from . import course_evidence as course
from . import harbor_analysis as layout
from . import harbor_receipts as prior
from .field_profiles import require
from .grid_policy import MODES, consistent
from .live_pilot import HERE


def span(vector, mode):
    require(
        mode in MODES
        and len(vector) == 3
        and all(type(x) is int and x % 5 == 0 for x in vector),
        "unmeasured grid point",
    )
    # Count the layers in which two or three axes still need to change.
    remaining = [abs(x) // 5 for x in vector]
    total = diagonals = 0
    for i in range(max(remaining)):
        total += 5
        if mode == "alternating" and sum(n > i for n in remaining) > 1:
            diagonals += 1
            if not diagonals % 2:
                total += 5
    return total


def diff(a, b):
    return [y - x for x, y in zip(a, b, strict=True)]


def trail(a, b):
    # Integer midpoints, lexicographic tie convention, symmetric on return.
    if a > b:
        return trail(b, a)[::-1]
    dx = diff(a, b)
    lengths = [abs(x) // 5 for x in dx]
    axes = sorted(range(3), key=lengths.__getitem__, reverse=True)
    used = {}
    result = []
    for tick in range(lengths[axes[0]] + 1):
        used[axes[0]] = tick
        for p, q in itertools.pairwise(axes):
            used[q] = (
                (2 * used[p] * lengths[q] + lengths[p]) // (2 * lengths[p])
                if lengths[p]
                else 0
            )
        result.append([x + (5 if dx[i] > 0 else -5) * used[i] for i, x in enumerate(a)])
    require(a != b and result[0] == a and result[-1] == b, "malformed leg")
    return result


def divide(a, b, mode):
    route = trail(a, b)
    steps = []
    while len(route) > 1:
        # Longest affordable prefix evaluated from the start of a fresh turn.
        n = max(
            i
            for i in range(1, min(len(route), 7))
            if span(diff(route[0], route[i]), mode) <= 30
        )
        path, route = route[: n + 1], route[n:]
        steps.append(path)
    return steps


@lru_cache(None)
def atlas(place, mode):
    content = (HERE / "horizon_map.mjs").read_bytes()
    require(
        hashlib.sha256(content).hexdigest()
        == "dc2655551ed3e383aeed1aa33b2f1c07b2684a6654c76d0c0f86a2417d1b0471",
        "changed map trace",
    )
    raw = content.decode()

    def route(name):
        return [
            (k, [5 * x, 5 * y, 0])
            for k, x, y in ast.literal_eval(
                re.search("const " + name + r" = (\[.*?\]);", raw, re.DOTALL)[1]
            )
        ]

    ground = route("trace")
    split = next(i for i, (label, _) in enumerate(ground) if label == "B6-side")
    cover, hoard = layout.POSITION[place]
    cave = [("B13-entry", list(layout.POINTS["B13-entry"])), ("B13-cover", list(cover))]
    if place == "raised":
        cave.extend(
            (k, list(layout.POINTS[k])) for k in ("B13-foot", "B13-stairs", "B13-rim")
        )
    cave.append(("B13-hoard", list(hoard)))
    paths = {}
    report = []

    def expand(nodes):
        seq = []
        for (a, start), (b, end) in itertools.pairwise(nodes):
            legs = divide(start, end, mode)
            for j, cells in enumerate(legs, 1):
                last = b if j == len(legs) else f"{b}~{j}"
                feet = span(diff(cells[0], cells[-1]), mode)
                for x, y, points in ((a, last, cells), (last, a, cells[::-1])):
                    paths[x, y] = points
                    report.append({"from": x, "to": y, "cells": points, "feet": feet})
                seq.append((a, last))
                a = last
        return seq

    floor = expand(ground)
    loot = expand(cave)
    eye = floor[
        : 1 + next(i for i, (_, b) in enumerate(floor) if b == "B6-side")
    ] + expand([ground[split], *route("north")])
    stamp = hashlib.sha256(
        json.dumps(report, separators=(",", ":")).encode()
    ).hexdigest()
    return {"layout": stamp, "paths": paths, "floor": floor, "loot": loot, "eye": eye}


def course_reading(row, plan, data, mode):
    eye = data["eye"]
    route = row["route"]
    lines = route["log"]
    raw = row["grid"]
    w = row["witness"]
    world = plan["world"]
    policy = plan["policy"]
    notes = policy.get("notes", "active")
    casts = [e for e in w["spells"] if e[1] == course.EYE]
    require(
        not world["survey"]
        and len(casts) == int(bool(lines))
        and bool(route["source"]) == bool(lines),
        "unpaid sensor",
    )
    require(
        len(lines) <= len(eye) and len({t["id"] for t in lines}) == len(lines),
        "reused observation",
    )
    flown = 0
    for i, (leg, t) in enumerate(zip(eye, lines)):
        path = data["paths"][leg]
        v = diff(path[0], path[-1])
        blocked = world["corridor"] == "blocked" and leg[1] == "B9"
        recorded = notes != "view" and notes != i + 1
        require(
            casts[0][0] == "wizard"
            and casts[0][3] <= t["at"] < casts[0][3] + 3600
            and (i == 0 or lines[i - 1]["at"] + 6 <= t["at"])
            and t["record"] is recorded
            and t["blocked"] is blocked,
            "invalid sensor turn",
        )
        require(
            t["vector"] == (v if recorded and not blocked else None), "invented course"
        )
        if not blocked:
            flown += span(v, mode)
    consistent(flown == raw["flown"], "wrong movement charge")
    status = route["status"]
    if lines:
        marker, stop = {
            "blocked": ("B9", "solid-barrier"),
            "unmeasured": ("B12", "unknown-cover"),
            "investigate": ("B12", "response-unknown"),
        }.get(world["corridor"], ("B13-entry", "visualized"))
        require(
            (eye[len(lines) - 1][1], status) == (marker, stop),
            "overran the visible route",
        )
    else:
        require(status is None, "unsupported sensor")
    picture = route["picture"]
    require(
        picture == (lines[-1]["at"] if status == "visualized" else None),
        "premature view",
    )
    msg = route["message"]
    require(
        bool(msg)
        == (
            picture is not None
            and all(x["vector"] for x in lines)
            and policy.get("tell", True)
        ),
        "bad handoff",
    )
    if msg:
        require(
            msg["origin"] == "cove"
            and msg["source"] == route["source"]
            and msg["event"] == lines[-1]["id"]
            and msg["actor"] == "wizard"
            and msg["recipient"] == "warlock"
            and msg["action"] not in [x["id"] for x in lines]
            and msg["count"] == len(lines)
            and msg["feet"]
            == list(map(sum, zip(*(t["vector"] for t in lines))))
            == [-215, -380, 0]
            and msg["observed"] == picture
            and msg["received"] >= picture + 6,
            "unearned report",
        )
    tickets = [e for e in w["spells"] if e[1] == course.DOOR]
    require(len(tickets) == len(route["transits"]) <= 2, "unpaid transit")
    for i, (e, cast) in enumerate(zip(route["transits"], tickets, strict=True)):
        who = e["actor"]
        require(
            (who, e["at"]) == (cast[0], cast[3])
            and picture is not None
            and picture < e["at"]
            and (e["from"], e["to"])
            == (("B13-entry", "cove") if i else ("cove", "B13-entry"))
            and e["outcome"] == "arrival"
            and world["landing"] == "clear"
            and not e["damage"]
            and e["offset"] == ([215, 380, 0] if i else [-215, -380, 0]),
            "unsupported transit",
        )
        require(
            any(
                who == m
                and zone == "cove"
                and at < e["at"]
                and cost
                and cost[i] == cast[2]
                for m, at, zone, cost in w["offers"]
            ),
            "unplanned payment",
        )
        require(
            who == "wizard"
            or msg
            and msg["recipient"] == who
            and msg["received"] < e["at"],
            "casting on private sight",
        )
    paid = [span(e["offset"], mode) for e in route["transits"]]
    consistent(
        paid == raw["ranges"] and all(d <= 500 for d in paid), "inconsistent teleport"
    )


@lru_cache(None)
def dragon(point, mode):
    return min(
        span(diff(point, [x, y, 40]), mode)
        for x in (95, 100, 105)
        for y in (45, 50, 55)
    )


def lair(row, plan, data, mode):
    raw = row["grid"]
    observations = row["observations"]
    hit = raw["touch"]
    visible = plan["world"].get("b13Cover", "total")
    start = "B13-entry"
    route = data["loot"] + [(b, a) for a, b in reversed(data["loot"])]
    track = [(start, [layout.POINTS[start]])] + [
        (b, data["paths"][a, b][1:]) for a, b in route
    ]
    if not row["route"]["transits"]:
        require(not observations["lair"], "no actual arrival")
        return
    require(observations["lair"], "unobserved arrival")
    previous = start
    # Notices repeat on arrival, at turn boundaries and during pickup.
    raw_samples = observations["lair"]
    require(
        all(a[0] <= b[0] for a, b in itertools.pairwise(raw_samples)), "contact clock"
    )
    samples = [
        next(rows) for _, rows in itertools.groupby(raw_samples, key=lambda v: v[1:])
    ]
    require(len(samples) <= len(track), "extra lair steps")
    for j, (_, zone, distance, cover, within, stealth, found) in enumerate(samples):
        destination, cells = track[j]
        for cell in cells:
            last = tuple(cell) == tuple(cells[-1])
            here = previous if destination == start and not last else destination
            shield = "total" if here == start else visible
            d = dragon(tuple(cell), mode)
            sight = d <= 60 and shield != "total"
            hearing = d <= 30 and here != start and (stealth is None or stealth <= 21)
            if sight or hearing or last:
                consistent(
                    cover == shield
                    and zone == here
                    and distance == d
                    and within is (d <= 60),
                    "inconsistent occupied-square range",
                )
                require(found is (sight or hearing), "guard response changed")
                if found:
                    stop = raw["interrupted"]
                    consistent(
                        (
                            stop is None
                            if last
                            else stop
                            == {
                                "from": previous,
                                "to": destination,
                                "point": list(cell),
                                "at": samples[j][0],
                                "step": cells.index(cell) + 1,
                            }
                        ),
                        "passed contact",
                    )
                    require(
                        j + 1 == len(samples)
                        and row["vane"] is None
                        and hit[:3] == [here, "Sablewing", d]
                        and hit[4] == (None if last else list(cell)),
                        "event after unresolved contact",
                    )
                    require(
                        ("blindsight" if sight else "hearing") in hit[3], "wrong sense"
                    )
                break
        previous = destination
    if not samples[-1][-1]:
        require(raw["interrupted"] is None, "spurious stop")
        require(
            len(samples) == len(track) and len(row["route"]["transits"]) == 2,
            "missing return",
        )


def inspect(mode, key, job):
    place, plan, row = job
    data = atlas(place, mode)
    consistent(
        row["grid"]["mode"] == mode and row["grid"]["layout"] == data["layout"],
        "map or movement disagreement",
    )
    course_reading(row, plan, data, mode)
    lair(row, plan, data, mode)
    walk(row, data, mode)
    if not row["grid"]["touch"] and row["port"]["items"][0]["taken"] is not None:
        legs = data["floor"] + (data["loot"] if row["route"]["transits"] else [])
        ft = 2 * sum(
            span(diff(data["paths"][k][0], data["paths"][k][-1]), mode) for k in legs
        )
        consistent(
            (row["grid"]["walk"], row["grid"]["moves"]) == (ft, 2 * len(legs)),
            "walking charge does not match round trip",
        )


def team(row, plan, choices):
    """Validate starting abilities and the timing of this crew's own decisions."""
    values = prior.regular(row, plan)
    t = row["team"]
    subject, partner = (plan["world"][k] for k in ("subject", "partner"))
    a, b = choices[subject], choices[partner]
    w = row["witness"]
    require(
        (
            t["subject"],
            t["partner"],
            t["identity"],
            t["reference"],
            t["slots"],
            t["spare"],
        )
        == (subject, partner, a["id"], a["source"], a["slots"], b["slots"])
        and [e[1] for e in w["crew"]] == ["Guard", "Guide", b["id"], a["id"]]
        and [e[3] for e in w["crew"][:2]] == [85, 64]
        and [e[2] for e in w["crew"][2:]] == [b["source"], a["source"]],
        "wrong lineup",
    )
    prior.capacity(row, a["slots"], b["slots"])
    require(
        t["original"] in (None, a["active"]) and t["support"] == b["active"],
        "unearned spells",
    )
    available = set(a["active"])
    if a["id"] == "Wizard":
        require(
            w["book"] and w["book"][0] == ["long-rest", None] and len(w["book"]) <= 2,
            "bad morning",
        )
        if len(w["book"]) > 1:
            require(
                w["rest"]
                and w["book"][1] == ["short-rest", ["Invisibility", course.EYE]]
                and any(x[0] == course.EYE for x in a["provenance"]),
                "missing learned spell",
            )
            available.add(course.EYE)
    else:
        require(not w["book"], "borrowed spellbook")
    require(
        sorted(available) == t["ready"]
        and all(
            spell in (available if who == "wizard" else b["active"])
            for who, spell, _, _ in w["spells"]
        ),
        "spell not ready",
    )
    layout.replay_guide(row)
    passed = set()
    last = -6
    for at, act, die, ok in t["rolls"]:
        require(
            at >= last + 6
            and act not in passed
            and ok is (die + 7 >= (15 if act == "hide" else 20))
            and (act != "unlock" or "pick-passage" in passed),
            "bad guide retry",
        )
        if ok:
            passed.add(act)
        last = at
    require(
        row["port"]["items"][0]["taken"] is None
        or {"pick-passage", "unlock"} <= passed,
        "unearned gem",
    )
    return values


def walk(row, data, mode):
    """The declared Guide route, truncated at the last paid step, including a mid-leg stop."""
    raw = row["grid"]
    path = []
    for name in ("floor", "loot"):
        path += data[name] + [(b, a) for a, b in reversed(data[name])]
    n = raw["moves"]
    require(0 <= n <= len(path), "invalid number of moves")
    stop = raw["interrupted"]
    length = 0
    for i, k in enumerate(path[:n], 1):
        steps = data["paths"][k]
        if i == n and stop:
            require(
                (stop["from"], stop["to"]) == k
                and 0 < stop["step"] < len(steps) - 1
                and steps[stop["step"]] == stop["point"] == raw["touch"][4],
                "wrong interruption",
            )
            steps = steps[: stop["step"] + 1]
        length += span(diff(steps[0], steps[-1]), mode)
    consistent(length == raw["walk"], "charged beyond actual stop")
    touched = raw["touch"]
    if touched:
        require(
            n > 0
            and touched[:2] == row["observations"]["contact"][:2]
            and row["vane"] is None,
            "unproved contact",
        )
        if touched[1] == "assassin":
            # Strongest passive check in B6. At the sheltered entry itself the
            # surf still masks local footsteps. Check the earliest audible cell.
            sentry = (270, 260, 0)

            def audible(v):
                return span(diff(v, sentry), mode) <= 30

            passage = path[path.index(("B6-entry", "B6-cover")) : n]
            visits = [cell for k in passage for cell in data["paths"][k][1:]]
            first = next(p for p in visits if audible(p))
            consistent(
                touched[4] == first and touched[2] == span(diff(first, sentry), mode),
                "wrong first hearing",
            )
            require(
                touched[3] == ["hearing"] and stop and not row["route"]["transits"],
                "past B6 alarm",
            )
    else:
        require(stop is None, "unsupported stop")


def envelope(place, mode):
    # Geometry only. No assumption of passable terrain, knowledge of the
    # treasure, an available interaction, a clear ray or a successful return.
    entry = layout.POINTS["B13-entry"]
    gem = layout.POSITION[place][1]
    shell = [
        tuple(x + step for x, step in zip(gem, v, strict=True))
        for v in itertools.product((-5, 0, 5), repeat=3)
        if any(v)
    ]
    gaps = [dragon(x, mode) for x in shell]
    return [
        span(diff(entry, gem), mode),
        dragon(gem, mode),
        min(gaps),
        max(gaps),
        sum(d > 60 for d in gaps),
    ]
