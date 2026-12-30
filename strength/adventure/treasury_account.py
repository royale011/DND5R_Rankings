"""Audit observations, movement, exposure, custody, and installation separately."""

import re
from itertools import product

from . import cove_watch_audit as old
from . import grid_audit as geom
from . import grid_policy as grid
from . import treasury_sight as sight
from .field_profiles import require

B, G, H, C = sight.B, sight.G, sight.H, sight.C
FIRST, SECOND = "B6-gem", "B13-gem"
SPOT = "B13-entry"
TARGET = sight.TARGET
LOOT = [150, 110, 0]
WALK = [
    [165, 90, 0],
    [165, 95, 0],
    [165, 100, 0],
    [160, 100, 0],
    [155, 100, 0],
    [155, 105, 0],
    LOOT,
]


def prefix(base, q, hash0, final):
    """There is one extra turn at the cove. Reuse the paid journey only
    if every value in the *new* raw prefix (including the clock) matches."""
    route = base["next"]
    if q["policy"]["inspect"]:
        actions = route["actions"]
        third = actions[2][1]
        when = actions[1][5]
        start = int(third[1:])

        def bump(obj):
            if isinstance(obj, list):
                return [bump(t) for t in obj]
            if isinstance(obj, dict):
                return {k: bump(t) for k, t in obj.items()}
            if (
                isinstance(obj, str)
                and re.fullmatch(r"a\d+", obj)
                and int(obj[1:]) >= start
            ):
                return f"a{int(obj[1:])+1}"
            return obj

        route = bump(route)
        route["actions"].insert(
            2, [B, third, "compare-sapphire", "main", when, when, *([None] * 5)]
        )
    require(bool(re.fullmatch(r"[a-f0-9]{64}", hash0)), "missing day record")
    return {
        **base,
        "initial": {**base["initial"], "prior": hash0},
        "next": route,
        "last": final,
    }


def range_to(m, location, p):
    x, y, z = location
    return min(
        geom.span(geom.diff([x + i, y + j, z], p), m)
        for i, j in product((-5, 0, 5), repeat=2)
    )


def dice(seed, kind):
    return sum(old.die(seed, "voice/" + kind, i, 6) for i in (1, 2))


def adjudicate(m, arm, q, r):
    seed = r["seed"]
    v = r["last"]
    n = r["next"]
    arrive = n["end"]
    prior = n["places"]
    require(
        n["stage"] == "arrived"
        and prior[4] == [FIRST, "cove", H]
        and prior[5] == [SECOND, "B13-hoard", None]
        and not v["rankEligible"],
        "premature transfer",
    )
    cfg = q["world"]["situation"]
    point = cfg["ledge"]
    covered = q["world"]["b13Cover"] == "total"
    exposed = cfg["entryOpen"]
    read = q["policy"]["inspect"]
    using = q["policy"]["retrieval"] == "hand"
    event = v["reach"]
    clue = event["specimen"]
    who = next(x for x in v["crew"] if x[0] == B)
    require(
        "blue sapphire eyes" in who[2]
        and v["trained"]
        and v["party"] == [[x, hp, k, p] for x, k, hp, p in r["initial"]["fire"]],
        "changed team",
    )
    if read:
        witness = n["actions"][2]
        require(
            clue
            == {
                "item": FIRST,
                "who": H,
                "actor": B,
                "at": witness[5],
                "action": witness[1],
                "from": who[1],
            }
            and n["actions"][1][2] == "give"
            and witness[5] < arrive,
            "object not examined",
        )
    else:
        require(clue is None, "unwitnessed sample")
    # Measure every square. The project supplies no frequency for any perch.
    ds = [range_to(m, point, t) for t in [TARGET, *WALK[1:]]]
    hearing = dice(seed, "hoard") * 5
    voice = dice(seed, "hand") * 10
    offer = n["departure"]["heard"]
    found = not covered and any(d <= 60 for d in ds[1:])
    dc = [e[6] + 7 for e in r["receipts"] if e[3] == "hide"][-1]
    heard_guide = any(d <= hearing and dc <= 21 for d in ds[1:])
    heard = voice >= min(ds[0], 80)
    tracker = (
        "shore-alert"
        if offer
        else (
            "entry-contact"
            if exposed
            else (
                "unidentified"
                if not read
                else (
                    ("hand-contact" if heard or not covered else "installed")
                    if using
                    else ("guide-contact" if (found or heard_guide) else "installed")
                )
            )
        )
    )
    rows = v["completed"]
    places = [list(p) for p in prior]
    slots = list(n["bardSlots"])
    costs = []
    expected = []

    def step(actor, op, channel, start, obj=None, hold=None, end=None, with_pc=None):
        index = len(expected)
        require(len(rows) > index, "missing " + op)
        k = rows[index][1]
        expected.append(
            [
                actor,
                k,
                op,
                channel,
                start,
                start if end is None else end,
                obj,
                with_pc,
                [hold] if hold else [],
            ]
        )
        return k

    def debit(token, pay):
        before = slots.copy()
        if pay:
            require(slots[3] > 0, "not enough 4th-level slots")
            slots[3] -= 1
        costs.append([B, token, True, before, slots.copy()])

    grid.consistent(
        v["companion"] == [165, 90, 0]
        and geom.span(geom.diff(TARGET, v["companion"]), m) == 5
        and ds[0] == v["observed"][0][-1][0][2],
        "wrong occupants or perch",
    )
    require(
        v["alarm"] == exposed
        and v["observed"][0][:5] == [arrive, B, SPOT, None, exposed],
        "wrong arrival",
    )
    end = arrive
    strides = []
    jumps = []
    if not offer and not exposed:
        step(G, "offer-passage", "exclusive", arrive, B, end=arrive + 6)
        end += 6
        k = step(B, "inspect-hoard", "main", end)
        sighting = event["discovery"]
        require(
            sighting
            == {
                "id": k,
                "actor": B,
                "at": end,
                "finding": "loose" if read else "unknown",
                "feet": geom.span(geom.diff(TARGET, LOOT), m) if read else None,
            },
            "unverified identification",
        )
        if read and using:
            end += 6
            k = step(
                B,
                "cast:Mage Hand",
                "main",
                end,
                hold=[SECOND, None, "sapphire-hand", "B13-hoard"],
            )
            debit(k, False)
            hand = event["hand"]
            signals = hand["signals"]
            grid.consistent(
                hand["id"] == k
                and hand["actor"] == B
                and hand["at"] == end
                and hand["until"] == end + 60
                and signals[0]
                == {
                    "voice": ds[0],
                    "target": ds[-1],
                    "heard": ds[0] <= voice,
                    "blind": not covered and ds[-1] <= 60,
                    "sight": not covered and ds[-1] <= 120,
                }
                and any(x["heard"] for x in signals) == heard,
                "wrong hearing or view",
            )
            if tracker == "installed":
                end += 6
                v0 = step(
                    B,
                    "draw-sapphire",
                    "main",
                    end,
                    hold=[SECOND, "sapphire-hand", None, SPOT],
                )
                require(
                    hand["control"]
                    == {
                        "id": v0,
                        "at": end,
                        "feet": 30,
                        "cells": WALK[::-1],
                    }
                    and end < hand["until"],
                    "unpaid draw",
                )
                step(G, "take", "free", end, SECOND, [SECOND, None, G, SPOT])
                end += 6
            else:
                places[5][2] = "sapphire-hand"
        elif read:
            end += 6

            def move(to, where, ft, debt):
                k = step(G, "move", "movement", end, to)
                strides.append([end, k, where, ft, debt])

            if not found and heard_guide:
                index = next(i for i in range(1, len(ds)) if ds[i] <= hearing)
                grid.consistent(
                    m == "square" and index <= 4, "unverified acoustic stop"
                )
                leg = "B13-turn" if index <= 2 else "B13-cover"
                if index > 2:
                    move("B13-turn", "B13-turn", 10, 0)
                start = SPOT if index <= 2 else "B13-turn"
                stop = leg if not index % 2 else f"stop/{start}>{leg}/1"
                move(leg, stop, 5 if index % 2 else 10, 0)
                places[3][1] = stop
                observation = next(o for o in v["observed"] if o[4])
                grid.consistent(
                    observation[:3] == [end, G, leg]
                    and observation[5][0]
                    == ["Sablewing", "total", ds[index], ["hearing"], True, dc],
                    "no acoustic witness",
                )
            elif found:
                # The first exposed cell for both near placements.
                grid.consistent(ds[1] <= 60 and m == "square", "reassess first contact")
                stop = "stop/B13-entry>B13-turn/1"
                move("B13-turn", stop, 5, 0)
                places[3][1] = stop
                z = v["observed"][-1]
                grid.consistent(
                    z[:5] == [end, G, "B13-turn", WALK[1], True]
                    and z[5][0][2] == ds[1]
                    and "blindsight" in z[5][0][3],
                    "unproved interruption",
                )
            else:
                # Adjacent arrival, then six steps each way around the rock.
                alt = int(m == "alternating")
                move("B13-turn", "B13-turn", 10, 0)
                move("B13-cover", "B13-cover", 10, 0)
                move("B13-hoard", "B13-hoard", 10, alt)
                step(G, "take", "free", end, SECOND, [SECOND, None, G, "B13-hoard"])
                end += 6
                move("B13-cover", "B13-cover", 10, alt)
                move("B13-turn", "B13-turn", 10, alt)
                move(SPOT, SPOT, 10, alt)
                require(
                    all(not x[4] for x in v["observed"]), "continued after discovery"
                )
    else:
        require(not event["discovery"], "inspected after contact")
    if tracker == "installed":
        k = step(B, "cast:Dimension Door", "main", end, "cove", with_pc=G)
        debit(k, True)
        vector = geom.diff(TARGET, sight.HOME)
        jumps.append(
            {
                **n["jumps"][0],
                "origin": TARGET,
                "destination": sight.HOME,
                "offset": vector,
                "feet": geom.span(vector, m),
                "from": SPOT,
                "to": "cove",
            }
        )
        leave = end + 6
        require(
            leave < r["night"] and leave < r["log"]["veil"]["until"],
            "late evacuation or expired spell",
        )
        end = leave + 8400
        for actor in (C, H, B, G):
            step(actor, "journey", "exclusive", leave, "square", end=end)
        for actor, item in ((H, FIRST), (G, SECOND)):
            step(actor, "dash", "main", end)
            step(actor, "move", "movement", end, "vane")
            end += 6
            step(actor, "install", "free", end, item, [item, actor, None, "vane"])
        places = [
            [C, "square", None],
            [H, "vane", None],
            [B, "square", None],
            [G, "vane", None],
            [FIRST, "vane", None],
            [SECOND, "vane", None],
        ]
    grid.consistent(
        v["strides"] == strides and v["returnTrip"] == jumps,
        "incorrect movement or return",
    )
    require(
        rows == expected
        and len({z[1] for z in rows}) == len(rows)
        and end == v["at"]
        and costs == v["debit"]
        and places == v["places"]
        and v["stage"] == tracker
        and bool(event["alert"]) == (tracker in ("guide-contact", "hand-contact"))
        and [z[:2] for z in v["spells"]]
        == [[C, n["casterSlots"]], [H, []], [B, slots], [G, []]],
        "unpaid consequences",
    )
    return {
        "grid": m,
        "case": arm,
        "seed": seed,
        "result": tracker,
        "bySoundAlone": int(tracker == "guide-contact" and not found),
        "byBlindsight": int(tracker == "guide-contact" and found),
        "entrance": ds[0],
        "first": ds[1],
        "closest": min(ds[1:]),
        "loot": ds[-1],
        "quiet": hearing,
        "heardFeet": voice,
        "compared": int(read),
        "recognised": int((event["discovery"] or {}).get("finding") == "loose"),
        "picked": int(any(o[2] == "take" for o in rows)),
        "exited": int(bool(jumps)),
        "mounted": int(tracker == "installed"),
        "left": end - 8412 if jumps else None,
        "deadline": r["night"],
        "stopped": end,
    }
