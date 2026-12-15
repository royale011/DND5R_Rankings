"""Check the full scouting leg independently of the scene's movement and spell offers."""

from functools import lru_cache
from itertools import pairwise

from . import cove_routes as routes
from . import cove_watch_audit as old
from . import grid_audit as geom
from . import grid_policy as grid
from . import treasury_lane as lane
from .field_profiles import require

C, G, B, H = "wizard", "rogue", "warlock", "cleric"
POINTS = {"cove": 0, "trail-30": 30, "trail-60": 60, "trail-65": 65}
TARGET = [160, 90, 0]
HOME = [375, 470, 0]


def site(name):
    return [375 + POINTS[name], 470, 0]


def sound(mode, seed, place, key):
    birds = ([5 * z for z in p] for p in lane.DATA["parrots"])
    d = min(geom.span(geom.diff(site(place), b), mode) for b in birds)
    dice = [old.die(seed, "voice/" + key, i, 6) for i in (1, 2)]
    return {"distance": d, "dice": dice, "heard": d <= sum(dice) * 10}


@lru_cache(None)
def itinerary(mode, far, wall, uncertain):
    paths = routes.MAP["paths"]
    points = (
        ([site(k) for k in reversed(POINTS)] if far else [])
        + [
            [5 * x, 5 * y, h]
            for p, h in (
                (paths["shore"], 0),
                (lane.DATA["west"], 0),
                (paths["north"], 5),
            )
            for x, y in p
        ]
        + [TARGET]
    )
    result = []
    for a, b in pairwise(points):
        if a == b:
            continue
        for leg in geom.divide(a, b, mode):
            grid.consistent(not routes.obstruction(leg), "known rock on new path")
            start, last = leg[0], leg[-1]
            v = geom.diff(start, last)
            block = wall and [240, 245, 0] in leg
            row = {
                "cells": leg,
                "vector": v,
                "feet": geom.span(v, mode),
                "approach": start[0] > 375,
                "obstructed": block,
                "to": "B13-entry" if last == TARGET else last,
            }
            row["from"] = start
            result.append(row)
            if block:
                return result, "solid-barrier"
            view = [p for p in leg if p[0] >= 210 and p[1] <= 110]
            row["observers"] = []
            if view:
                for k, pos in sorted(routes.MAP["watchers"].items()):
                    d = min(routes.gap(p, pos, mode) for p in view)
                    if d <= 60:
                        row["observers"].append(
                            {
                                "name": k,
                                "feet": d,
                                "sight": True,
                                "response": (
                                    "unresolved" if uncertain else "hold-ambush"
                                ),
                            }
                        )
                if row["observers"] and uncertain:
                    return result, "response-unknown"
    return result, "visualized"


def anchors(mode, offset, far):
    candidates = []
    for k in POINTS if far else ["cove"]:
        drift = geom.diff(HOME, site(k))
        v = geom.diff(drift, offset)
        candidates.append(
            {"place": k, "drift": drift, "vector": v, "feet": geom.span(v, mode)}
        )
    return candidates


def inspect(mode, q, r, base):
    n = r["next"]
    ref = base["initial"]["roster"][0] != "Wizard"
    seed = r["seed"]
    require(
        seed == q["world"]["seed"] == base["seed"]
        and n["start"] == r["end"]
        and n["end"] < r["night"]
        and n["prepared"] is (not ref)
        and n["bardBefore"] == base["after"]
        and {k: v for k, v in r.items() if k != "next"}
        == {
            **{k: v for k, v in base.items() if k != "road"},
            "initial": {**base["initial"], "prior": r["initial"]["prior"]},
        },
        "changed first expedition",
    )
    p = q["policy"]
    far = p["far"]
    corridor = q["world"]["corridor"]
    eye = n["eye"]
    charges = []
    time = r["end"]
    slots = {C: list(n["before"]), B: list(n["bardBefore"])}
    log = iter(n["actions"])
    tokens = set()

    def pay(who, op, ch, to=None, partner=None, level=None, item=None, target=None):
        nonlocal time
        record = next(log, None)
        require(
            record is not None and record[1] not in tokens, "absent or repeated action"
        )
        token = record[1]
        tokens.add(token)
        end = time + 6 * (ch == "exclusive")
        require(
            record == [who, token, op, ch, time, end, to, partner, level, item, target],
            "unfunded action " + op,
        )
        if level:
            before = slots[who].copy()
            require(before[level - 1] > 0, "slot unavailable")
            slots[who][level - 1] -= 1
            charges.append([who, token, time, True, before, slots[who].copy()])
        time = end
        return token

    came = r["stop"] == "returned"
    places = [
        [C, "cove", None],
        [H, "cove", None],
        [B, "cove", None],
        [G, r["guide"], None],
        ["B6-gem", r["gem"]["at"], r["gem"]["holder"]],
        ["B13-gem", "B13-hoard", None],
    ]

    def finish(stage):
        require(
            next(log, None) is None
            and n["stage"] == stage
            and n["end"] == time
            and n["charges"] == charges
            and slots[C] == n["casterSlots"]
            and slots[B] == n["bardSlots"]
            and n["places"] == places,
            "postcondition " + stage,
        )
        if stage != "arrived":
            require(
                n["relay"] is None
                and not n["jumps"]
                and "departure" not in n
                and "anchors" not in n,
                "unearned transit",
            )
        if stage in ("not-back", "no-eye"):
            require(
                eye
                == {
                    "direction": None,
                    "sensor": None,
                    "picture": None,
                    "log": [],
                    "course": None,
                }
                and "voice" not in n,
                "absent scout",
            )
        return stage

    if not came:
        return finish("not-back")
    require(
        r["gem"]["holder"] == G
        and r["guide"] == "cove"
        and r["log"]["west"]
        and r["log"]["opened"],
        "no witness",
    )
    time += 6
    if not ref:
        who = pay(G, "describe-return-route", "exclusive")
        require(
            eye["direction"]
            == {
                "at": time,
                "id": who,
                "from": G,
                "to": C,
                "through": "west-opening",
                "walked": lane.NAMES[: lane.BANK + 2],
            },
            "unearned directions",
        )
    pay(G, "give", "free", item="B6-gem", target=H)
    places[4][2] = H
    if ref:
        return finish("no-eye")
    if far:
        for dest in list(POINTS)[1:]:
            pay(C, "move", "movement", dest)
            time += 6
    cast = time
    token = pay(C, "cast:Arcane Eye", "main", level=4)
    voice = sound(mode, seed, "trail-65" if far else "cove", "eye")
    grid.consistent(voice == n["voice"], "voice distance")
    if voice["heard"]:
        steps, status = [], "active"
    else:
        if far:
            for dest in list(POINTS)[-2::-1]:
                time += 6
                pay(C, "move", "movement", dest)
        steps, status = itinerary(
            mode, far, corridor == "blocked", corridor == "investigate"
        )
    picture = None
    blocked = status == "solid-barrier"
    seen = status == "visualized"
    require(
        eye["sensor"]
        == {
            "id": token,
            "at": cast,
            "until": cast + 3600,
            "index": len(steps) - int(blocked),
            "status": status,
        },
        "wrong stop",
    )
    notes = []
    missing = 0
    vector = [0, 0, 0]
    require(len(steps) == len(eye["log"]), "path length")
    for i, (e, actual) in enumerate(zip(steps, eye["log"], strict=True)):
        time += 6
        a = pay(C, "guide-eye", "bonus")
        grid.consistent(
            actual == {**e, "id": a, "at": time}, "movement, clock or observers"
        )
        require(time < cast + 3600, "concentration expired")
        if e["approach"]:
            continue
        mark = i != p["skip"]
        missing += int(not mark and not e["obstructed"])
        v = e["vector"] if mark and not e["obstructed"] else None
        notes.append(
            {
                "id": a,
                "at": time,
                "record": mark,
                "blocked": e["obstructed"],
                "vector": v,
            }
        )
        if v:
            vector = [x + y for x, y in zip(vector, v, strict=True)]
    if seen:
        picture = {
            "id": notes[-1]["id"],
            "at": time,
            "from": "cove",
            "to": "B13-entry",
            "basis": "visualized",
            "totalCover": True,
        }
    require(
        eye["picture"] == picture
        and eye["course"]
        == {
            "actor": C,
            "origin": "cove",
            "started": cast,
            "source": token,
            "expires": cast + 3600,
            "marked": seen,
            "missing": missing,
            "notes": notes,
            "stopped": blocked,
        },
        "retrospective measurement",
    )
    if not seen:
        return finish("voice" if voice["heard"] else "sensor-stop")
    time += 6
    if missing:
        return finish("no-course")
    event = pay(C, "explain-course", "exclusive")
    require(
        n["relay"]
        == {
            "actor": C,
            "recipient": B,
            "received": time,
            "source": token,
            "origin": "cove",
            "feet": vector,
            "count": len(notes),
            "observed": picture["at"],
            "event": picture["id"],
            "action": event,
        },
        "second-hand knowledge",
    )
    options = anchors(mode, vector, far)
    chosen = next(k for k in reversed(options) if k["feet"] <= 500)
    grid.consistent(
        n["anchors"] == options and vector == geom.diff(HOME, TARGET), "origin shifted"
    )
    for option in options[1 : options.index(chosen) + 1]:
        for actor in (B, G):
            pay(actor, "move", "movement", option["place"])
        time += 6
    pay(G, "offer-passage", "exclusive", B)
    pay(B, "cast:Dimension Door", "main", "B13-entry", G, 4)
    places[2][1] = places[3][1] = "B13-entry"
    where = chosen["place"]
    grid.consistent(
        n["departure"] == sound(mode, seed, where, "door")
        and n["jumps"]
        == [
            {
                "from": where,
                "origin": site(where),
                "destination": TARGET,
                "to": "B13-entry",
                "ids": [B, G],
                "offset": chosen["vector"],
                "feet": chosen["feet"],
                "sourceRef": "5etools-src/data/spells/spells-xphb.json#/spell/99",
                "faces": [],
                "outcome": "arrival",
            }
        ],
        "unverified jump",
    )
    return finish("arrived")
