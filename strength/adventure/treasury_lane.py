"""Independent proof for the approach below the plank.
The previous model's vestibule and the cliff-side room are distinct places.
"""

import itertools
import json
from functools import lru_cache

from . import cove_routes
from . import cove_watch_audit as old
from . import grid_audit as geom
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT
from .validation import digest

DATA = json.loads((HERE / "treasury_approach.json").read_bytes())


def trace():
    anchors = [
        (5 * x, 5 * y, 0)
        for part in ("shore", "west", "vault")
        for x, y in (DATA if part == "west" else cove_routes.MAP["paths"])[part]
    ]
    return [list(anchors[0])] + [
        p
        for a, b in itertools.pairwise(anchors)
        if a != b
        for p in geom.trail(list(a), list(b))[1:]
    ]


PATH = trace()
SITES = [tuple(x // 5 for x in v[:2]) for v in PATH]
NAMES = [old.LABELS.get(k, f"track-{i}") for i, k in enumerate(SITES)]
BANK = NAMES.index("west-bank")
LOCK = NAMES.index("B6-door")
END = len(SITES) - 1
OFFSET = BANK - old.BANK
LOOKOUTS = {
    "Raven": DATA["parrots"],
    "Pirate": DATA["pirates"],
    "Pirate Captain": DATA["pier"],
    "Giant Crocodile": [
        [DATA["crocodile"][0] + x, DATA["crocodile"][1] + y, 0]
        for x, y in itertools.product(range(3), repeat=2)
    ],
}


def inside_hut(img, point):
    i, j = point
    (shape,) = [e["points"] for e in img["mapRegions"] if e["area"] == "2c9"]
    x = i * 10.91 * img["width"] / 900
    y = j * 10.92 * img["height"] / 1166
    return (
        sum(
            (v > y) != (w > y) and x < a + (y - v) * (c - a) / (w - v)
            for (a, v), (c, w) in zip(shape, shape[1:] + shape[:1])
        )
        % 2
        == 1
    )


def rules():
    result = {}
    for lang in ("src", "cn"):
        folder = ROOT / ("5etools-" + lang) / "data"
        source = json.loads(
            (folder / "adventure/adventure-drde-bts.json").read_bytes()
        )["adventureData"][0]["data"][1]["entries"][7]["entries"]
        zone = source[6]["entries"]
        require(
            zone[3]["id"] == "2c6"
            and zone[2]["entries"][-2]["id"] == "2c4"
            and zone[6]["entries"][1]["id"] == "2d4",
            "wrong region",
        )
        image = source[0]["images"][0]
        crew = json.loads((folder / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ]
        group = [crew[i] for i in (367, 343, 178, 345)]
        require(
            [g["passive"] for g in group] == [13, 11, 10, 15]
            and group[2]["size"] == ["H"],
            "unknown observer",
        )
        if lang == "src":
            require(
                inside_hut(image, (40, 65))
                and not any(inside_hut(image, t) for t in SITES),
                "review B3",
            )
            require(
                "10 feet" in str(zone[2]["entries"][-2])
                and "30 feet" in zone[6]["entries"][0],
                "verify ledge or singing",
            )
        result[lang] = [
            digest(v) for v in (image, zone[1], zone[2], zone[3], zone[6], *group)
        ]
    return result


def bad(points):
    def rect(k, area):
        a, b, c, d = DATA[area]
        return a <= k[0] <= c and b <= k[1] <= d

    occupied = {tuple(x[:2]) for g in LOOKOUTS.values() for x in g if x[-1] == 0}
    invalid = set()
    for start, end in itertools.pairwise(points):
        for q in itertools.product(*zip(start, end)):
            if q in occupied or rect(q, "hut") or rect(q, "steps"):
                invalid.add(q)
    return sorted(invalid)


def old_gate():
    def inspect(m, k, points):
        grid.consistent(not bad(points), "B3 and steps")

    try:
        return grid.choose(
            {
                m: {
                    "west": [
                        tuple(q[:2]) for q in ((a // 5, b // 5) for a, b, _ in old.LANE)
                    ]
                }
                for m in grid.MODES
            },
            inspect,
        )
    except grid.RangeConflict:
        conflict = bad([(x // 5, y // 5) for x, y, _ in old.LANE])
        require((40, 65) in conflict and (41, 66) in conflict, "changed prior marker")
        return {"primary": None, "quarantined": list(grid.MODES), "cells": conflict}


@lru_cache(None)
def distance(m, i, kind):
    return min(
        geom.span(geom.diff(PATH[i], [5 * v for v in q]), m) for q in LOOKOUTS[kind]
    )


def approach(m, r):
    points = []
    song = None
    west = PATH[BANK + 1]
    for t, i, op, *_ in r["log"]["mapLog"]:
        if op != "move" or not 0 < i < BANK:
            continue
        point = PATH[i]
        inbound = not r["log"]["west"] or t <= next(
            x[0] for x in r["log"]["mapLog"] if x[2] == "west-open"
        )
        d = geom.span(geom.diff(point, west), m)
        if inbound and d <= 30 and song is None:
            song = {"at": t, "point": point, "range": d, "source": "DrDe-BtS:2d4"}
        x, y, _ = point
        z = "B1" if x >= 270 else "B2" if y >= 290 else None
        if not z:
            continue
        points.append((t, i, z, inbound))
    actual = r["log"]["approach"]
    require(
        song == actual["song"] and len(points) == len(actual["channels"]),
        "missing approach or room signal",
    )
    hides = [e[6] for e in r["receipts"] if e[3] == "hide"]
    boosted = (r.get("gift") or {}).get("spent")
    total = hides[-1] + 7
    if boosted and boosted["skill"] == "Stealth":
        total = boosted["total"]
    found = None
    for (t, i, z, inbound), record in zip(points, actual["channels"], strict=True):
        tag = "approach/" + z + ("/in" if inbound else "/out")
        radius = 5 * sum(old.die(r["seed"], tag, j, 6) for j in (1, 2))
        expected = []
        for kind, passive in (
            [("Raven", 13)]
            if z == "B1"
            else [("Pirate", 11), ("Giant Crocodile", 10), ("Pirate Captain", 15)]
        ):
            gap = distance(m, i, kind)
            hears = gap <= radius
            expected.append([kind, gap, hears, hears and passive >= total])
        require(
            not found
            and total >= 15
            and record[:7] == [t, i, z, inbound, total, bool(r["paid"]), radius],
            "hidden or unauthorized roll",
        )
        grid.consistent(record[7] == expected, "different outside channels")
        if any(o[3] for o in expected):
            found = (t, i, z)
    return found


def inspect(q, r, m, ref):
    """Reconstruct every paid turn of a no-investigation day. The west
    room has an identical suffix, so use the earlier sensory audit there."""
    grid.consistent(
        not bad(SITES)
        and not cove_routes.obstruction(PATH)
        and PATH[BANK:] == old.LANE[old.BANK :],
        "different common corridor",
    )
    require(
        r["seed"] == q["world"]["seed"]
        and r["label"] == "working"
        and not r["rankEligible"]
        and not r["faults"]
        and r["end"] < r["night"],
        "different route or deadline",
    )
    old.road(r)
    outcome = approach(m, r)
    gift = q["policy"]["gift"]
    magic = q["policy"]["veil"]
    record = r["gift"]
    if gift:
        require(
            gift == "reserve"
            and record
            and (record["at"], record["until"])
            == (r["initial"]["start"], r["initial"]["start"] + 3600),
            "invalid grant",
        )
        g = record["token"]
        t = record["at"]
        require(
            record
            == {
                "at": t,
                "until": t + 3600,
                "token": g,
                "who": old.W,
                "target": old.G,
                "die": 10,
                "before": 5,
                "after": 4,
                "source": "XPHB:5etools-src/data/class/class-bard.json#/classFeature/28",
                "spent": record["spent"],
            }
            and r["debits"] == [[t, g, 5, 5, True, False], [t, g, 5, 4, False, False]]
            and r["receipts"][0]
            == [t, old.W, g, "west-inspire", "bonus", None, None, []],
            "missing resource debit",
        )
    else:
        require(not record and not r["debits"], "unearned bonus")
    old.validate_payment(q, {**r, "receipts": r["receipts"][int(bool(gift)) :]}, ref)
    seed = r["seed"]
    unit = old.G
    commands = list(r["receipts"][int(bool(gift)) + int(magic) :])
    tape = []
    room = []
    used = None
    stopped = None
    i = 0
    dc = None
    locks = tries = 0
    entry = tool = picked = open0 = gem = False

    def amount(skill, ordinal, face, needed):
        nonlocal used
        value = face + 7
        if (
            record
            and not used
            and value < needed
            and (skill == "Tools" or ordinal == 2)
        ):
            roll = old.die(seed, "inspiration/" + skill, ordinal, 10)
            used = {
                "at": now,
                "action": commands[0][2],
                "original": value,
                "die": roll,
                "dc": needed,
                "total": value + roll,
                "attempt": ordinal,
                "skill": skill,
            }
            value += roll
        return value

    for j, (now, price, budget) in enumerate(r["stats"]):
        require(
            not stopped and now == r["initial"]["start"] + j * 6 and budget == 30,
            "changed round",
        )
        charge = odd = 0
        free = action = False
        if entry and i >= BANK:
            room.append((now, i - OFFSET, "begin", None, dc))
        alarm = r["log"]["alarm"]
        if alarm and alarm["at"] == now and alarm["event"] == "look":
            require(entry and not price, "ignored search")
            stopped = "B6"
            continue
        for _ in range(16):
            if stopped:
                break
            op = None
            arg = die = sound = None
            channel = "main"
            changes = []
            if gem and i == 0:
                stopped = "returned"
                break
            if not dc:
                if tries == 2:
                    stopped = "hide-window"
                    break
                if action:
                    break
                require(i == 0, "late re-hide")
                tries += 1
                die = old.guide.face(seed, "cove", "Stealth", tries)
                s = amount("Stealth", tries, die, 15)
                dc = s if s >= 15 else None
                op = "hide"
            elif i == BANK and not entry:
                op = "west-open"
                channel = "free"
                entry = True
                sound = "west"
            elif i == LOCK and not open0:
                if not tool:
                    if free:
                        break
                    op = "hold"
                    channel = "free"
                    arg = "rogue-tools"
                    tool = True
                elif not picked:
                    if locks == 32:
                        stopped = "lock-window"
                        break
                    if action:
                        break
                    op = "unlock"
                    locks += 1
                    sound = "lock/" + str(locks)
                    die = old.guide.face(seed, "B6-door", "Tools", locks)
                    picked = amount("Tools", locks, die, 20) >= 20
                else:
                    if free and action:
                        break
                    channel = "main" if free else "free"
                    op = "open-door"
                    open0 = True
                    sound = "swing"
            elif i == END and not gem:
                if tool:
                    if free:
                        break
                    channel = "free"
                    op = "stow"
                    arg = "rogue-tools"
                    tool = False
                else:
                    if free and action:
                        break
                    channel = "main" if free else "free"
                    op = "take"
                    arg = "B6-gem"
                    gem = True
                    sound = "lift"
                    changes = [[arg, NAMES[i], NAMES[i], None, unit]]
            else:
                nxt = i + (-1 if gem else 1)
                a, b = SITES[i], SITES[nxt]
                dia = m == "alternating" and a[0] != b[0] and a[1] != b[1]
                fee = 5 + 5 * int(dia and odd)
                if fee + charge > budget:
                    break
                require(
                    (nxt <= BANK or entry) and (nxt <= LOCK or open0), "closed portal"
                )
                odd ^= int(dia)
                charge += fee
                op = "move"
                channel = "movement"
                arg = NAMES[nxt]
                changes = [[unit, NAMES[i], arg, None, None]]
                if gem:
                    changes.append(["B6-gem", NAMES[i], arg, unit, unit])
                i = nxt
                if outcome and (now, i) == outcome[:2]:
                    stopped = outcome[2]
                if entry and i >= BANK:
                    sound = "leave" if gem else "enter"
            if channel == "main":
                require(not action, "reused action")
                action = True
            if channel == "free":
                require(not free, "reused free interaction")
                free = True
            require(commands, "missing action")
            event = commands.pop(0)
            token = event[2]
            require(
                event == [now, unit, token, op, channel, arg, die, changes],
                "unpaid movement or change of custody",
            )
            tape.append([now, i, op, token, None if op == "unlock" else channel])
            if sound:
                key = {
                    "west-open": "west",
                    "open-door": "swing",
                    "take": "lift",
                    "unlock": "pick",
                    "move": "step",
                }[op]
                room.append((now, i - OFFSET, key, sound, dc))
                if (
                    alarm
                    and alarm["at"] == now
                    and alarm["point"] == PATH[i]
                    and alarm["event"] == key
                ):
                    stopped = "B6"
        else:
            raise ValueError("turn did not terminate")
        grid.consistent(charge == price, "different costs")
    log = r["log"]
    require(
        stopped
        and stopped == r["stop"]
        and r["end"] == r["stats"][-1][0]
        and log["mapLog"] == tape
        and not commands
        and (not gift or used == record["spent"])
        and r["guide"] == NAMES[i]
        and log["west"] == entry
        and log["opened"] == open0
        and log["contact"] == (stopped if stopped in ("B1", "B2", "B6") else None),
        "changed end state",
    )
    require(
        r["gem"]
        == {
            "id": "B6-gem",
            "kind": "item",
            "at": NAMES[i] if gem else "B6-room",
            "holder": unit if gem else None,
            "zone": None if gem else "B6-room",
        },
        "unpaid cargo",
    )
    old.perception(m, q["world"]["situation"]["west"], seed, room, log)
