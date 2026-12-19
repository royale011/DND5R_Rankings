"""Reprice, reconstruct and verify the day without using a score as a trigger."""

import hashlib
import json
from collections import Counter
from itertools import pairwise

from . import grid_audit as grid
from . import harbor_matching as guide
from . import reach_audit as approach
from .field_profiles import require
from .grid_policy import consistent
from .reach_edition import BARD, WIZARD

DRAGON = "Sablewing"
MONSTERS = {DRAGON: 195, **{f"mantle-{i}": 22 for i in range(3)}}
PADS = {
    "pilot": (160, 90, 0),
    "guide": (165, 90, 0),
    "second": (165, 85, 0),
    "guard": (160, 85, 0),
}
DD = "Dimension Door"
ENTRY = "B13-entry"
HOARD = "B13-hoard"
NIGHT = 61200


def face(seed, role):
    for i in range(32):
        code = json.dumps(["2D/reach/initiative", seed, role, i], separators=(",", ":"))
        a = int.from_bytes(hashlib.sha256(code.encode()).digest()[:4], "big")
        if a < 4294967280:
            return a % 20 + 1
    raise ValueError("missing roll")


def check_start(r, q):
    b = r["battle"]
    policy = q["world"]["situation"]
    world = q["world"]
    require(
        r["fire"] == 1
        and {i for i, _ in r["victims"]} == {"pinned", "unconscious", "kitchen"}
        and all(28806 <= x < NIGHT for _, x in r["victims"]),
        "changed rescue",
    )
    require(
        r["roster"]
        == [
            world["subject"].split(":")[0],
            "Guard",
            world["partner"].split(":")[0],
            "Guide",
        ],
        "wrong members",
    )
    require(
        all(
            b[k] == policy[k]
            for k in ("form", "strategy", "formation", "focus", "casualties")
        ),
        "changed plan",
    )
    passed = set()
    counts = Counter()
    previous = -6
    for t, name, raw, ok in r["checks"]:
        counts[name] += 1
        room = {"hide": "cove", "unlock": "B6-door", "pick-passage": "B5-lock"}[name]
        require(
            t >= previous + 6
            and name not in passed
            and raw
            == guide.face(
                r["seed"], room, "Stealth" if name == "hide" else "Tools", counts[name]
            )
            and ok == (raw + 7 >= (15 if name == "hide" else 20)),
            "unmatched Guide",
        )
        previous = t
        if ok:
            passed.add(name)
    if r["travel"]:
        require(
            len(passed) == 3
            and r["knowledge"]["source"] is not None
            and r["approach"]
            and r["port"]["items"][0]["taken"]
            < r["knowledge"]["source"]
            < r["travel"][0][0],
            "unobserved entry",
        )
    expect = (
        world["subject"] == WIZARD
        and world["partner"] == BARD
        and b["formation"] == "team"
        and bool(r["travel"])
    )
    require(
        len(b["arrival"]) == (2 if expect else int(bool(r["travel"])))
        and bool(b["extra"]) == expect,
        "invented support",
    )
    require(bool(b["shape"]) == (expect and b["form"] == "prior"), "unearned pre-cast")
    if b["shape"]:
        f = b["shape"]
        require(
            f["caster"] == "warlock"
            and f["beneficiary"] == "cleric"
            and f["at"] < r["travel"][0][0]
            and f["until"] == f["at"] + 3600
            and f["at"] == r["knowledge"]["shapeAt"]
            and [f["at"], "warlock", "Polymorph", 4, "main", f["id"]] in b["charges"],
            "unpaid transformation",
        )


def check_payment(r, *, relief=None):
    b = r["battle"]
    used = set()
    balances = {t[0]: t[4].copy() for t in r["slots"]}
    seen = set()
    costs = []
    for at, p, spell, rank, channel, identifier in r["paid"]:
        require(
            p in ("wizard", "warlock") and identifier not in seen and at < NIGHT,
            "foreign payment",
        )
        seen.add(identifier)
        require(
            channel == ("bonus" if spell == "Healing Word" else "main"), "wrong action"
        )
        if rank:
            require(
                (at, p) not in used and 1 <= rank <= len(balances[p]), "double slot"
            )
            used.add((at, p))
            balances[p][rank - 1] -= 1
            require(balances[p][rank - 1] >= 0, "slot debt")
        else:
            require(spell in ("Vicious Mockery", "Mage Hand"), "unpaid leveled spell")
        if spell not in (DD, "Arcane Eye", "Mage Hand"):
            costs.append([at, p, spell, rank, channel, identifier])
    require(costs == b["charges"], "incorrect contest charge")
    for at, p, rank in b["shields"]:
        require(
            p == "wizard"
            and r["roster"][0] == "Wizard"
            and 1 <= rank <= 5
            and b["started"]["at"] <= at < NIGHT,
            "unearned reaction",
        )
        balances[p][rank - 1] -= 1
    require(
        all(t[5] == balances[t[0]] and min(t[5], default=0) >= 0 for t in r["slots"]),
        "unbalanced stock",
    )
    tickets = [(at, p, k) for at, p, name, k, _, _ in r["paid"] if name == DD]
    requested = [(e[0], e[1], e[4]) for e in r["travel"]]
    if relief:
        requested.extend((j["at"], j["ids"][0], j["rank"]) for j in relief["jumps"])
    require(sorted(tickets) == sorted(requested), "transit without payment")
    return True


def check_trip(r, mode, *, relief=None):
    b = r["battle"]
    there = set()
    for i, (at, actor, friend, to, rank, feet, delta) in enumerate(r["travel"]):
        inbound = to == ENTRY
        require(
            to in (ENTRY, "cove") and rank >= 4 and actor in ("wizard", "warlock"),
            "invalid jump",
        )
        if actor == "warlock":
            k = r["knowledge"]
            require(
                k["note"] == [-215, -380, 0]
                and type(k["relay"]) is int
                and k["source"] < k["relay"] < at,
                "borrowed survey",
            )
        consistent(
            delta == ([-215, -380, 0] if inbound else [215, 380, 0])
            and grid.span(delta, mode) == feet <= 500,
            "inconsistent jump range",
        )
        if inbound:
            u = b["arrival"][i]
            require(
                (u["id"], u["at"], u["partner"]) == (actor, at, friend)
                and not {actor, friend} & there,
                "unfunded passenger",
            )
            expected = [
                PADS["second" if i else "pilot"],
                PADS["guard" if i else "guide"],
            ]
            consistent(
                [tuple(u["caster"]), tuple(u["companion"])] == expected
                and grid.span(grid.diff(*expected), mode) == 5,
                "reused destination",
            )
            there.update((actor, friend))
        else:
            require(
                actor in there
                and (friend in there if friend else b["replacement"] == actor),
                "missing passenger",
            )
            there.remove(actor)
            if friend:
                there.remove(friend)
    if relief:
        for j in relief["jumps"]:
            if j["obstructed"]:
                continue
            actors = set(j["ids"])
            if j["to"] == "cove":
                require(actors <= there, "missing return passenger")
                there -= actors
            else:
                require(not actors & there, "second arrival while still inside")
                there.update(actors)
    require(
        (
            there
            == {t[0] for t in r["slots"] if t[-1] not in ("square", "vane", "cove")}
            if r["travel"]
            else not b["combat"]
        ),
        "discontinuous trip",
    )
    a = r["reach"]["alert"]
    if a:
        if a["trigger"] == "spell":
            signals = approach.signals("original", mode, False, 8)
            consistent(
                [(t["voice"], t["target"]) for t in a["signals"]]
                == [(x["voice"], x["target"]) for x in signals],
                "different observer points",
            )
        if a["trigger"] == "guide":
            first = r["touch"][3]
            consistent(
                bool(first)
                and grid.span(grid.diff(PADS["pilot"], first), mode) == a["distance"],
                "wrong stop",
            )
    if b["combat"]:
        positions = b["combat"]["initial"]
        require(
            len(positions) == 2 * len(b["arrival"]) + 4, "absent traveller participated"
        )
        for person in b["started"]["actors"]:
            ident = person["id"]
            role = person["role"]
            pos = next(x[6] for x in positions if x[0] == ident)
            target = (
                r["touch"][3]
                if role == "guide" and a["trigger"] == "guide"
                else PADS[role]
            )
            consistent(tuple(pos) == tuple(target), "different entry position")
        require(
            b["started"]["at"]
            == max([a["at"], *[p["ready"] for p in b["started"]["actors"]]]),
            "overlapping turn",
        )


def check_items(r, *, relief=None):
    b = r["battle"]
    port = r["port"]
    require(
        port["nightAt"] == NIGHT
        and len(port["items"]) == 2
        and port["closed"] >= NIGHT,
        "wrong nightfall",
    )
    living = {v[0] for v in r["slots"] if not v[3]}
    if b["replacement"]:
        require(
            b["replacement"] == b["pilot"]
            and "rogue" not in living
            and b["casualties"] == "survivors"
            and b["combat"]["victory"],
            "ineligible successor",
        )
    for i, c in enumerate(port["items"]):
        last = -1
        owner = taken = leave = home = installed = carrier = None
        for idx, t, action, where, p in c["custody"]:
            require(idx > last and installed is None, "bad custody order")
            last = idx
            if action == "take":
                require(
                    owner is None
                    and taken is None
                    and (
                        p in ("rogue", b["replacement"])
                        or relief
                        and i == 1
                        and p == relief["pile"]
                        and where == HOARD
                    )
                    and p
                    and t < NIGHT,
                    "unearned pickup",
                )
                if not i:
                    require(where == "B6-room", "wrong first gem")
                if i:
                    if where == ENTRY:
                        require(
                            r["reach"]["hand"]["control"]["at"] <= t,
                            "no delivery by the hand",
                        )
                    else:
                        require(where == HOARD, "incorrect pickup area")
                taken = t
            elif action == "split-transfer":
                require(
                    relief
                    and (t, owner, p, i) in relief["handoffs"]
                    and where == ENTRY,
                    "unproved emergency transfer",
                )
            elif action == "split-jump":
                require(
                    relief
                    and owner == p
                    and any(
                        t == j["at"]
                        and p in j["ids"]
                        and not j["obstructed"]
                        and where == j["to"]
                        for j in relief["jumps"]
                    ),
                    "unpaid recovery transfer",
                )
            elif action == "recover-cargo":
                require(
                    i == 0
                    and owner == "rogue"
                    and p == b["replacement"]
                    and where == ENTRY,
                    "forged handoff",
                )
            elif action == "cast:Mage Hand":
                require(
                    i == 1
                    and owner is None
                    and p == "sapphire-hand"
                    and where == HOARD
                    and t == r["reach"]["hand"]["at"],
                    "invalid grip",
                )
            elif owner == "sapphire-hand":
                require(
                    p is None
                    and (
                        (
                            where == ENTRY
                            and action == "draw-sapphire"
                            and t
                            == r["reach"]["hand"]["control"]["at"]
                            >= r["reach"]["hand"]["at"] + 6
                        )
                        or (
                            where == HOARD
                            and action in ("end-sapphire-hand", "cast:Dimension Door")
                            and t == r["reach"]["hand"]["ended"]["at"]
                        )
                    ),
                    "false release",
                )
            elif action == "journey":
                require(
                    where == "square"
                    and owner == p
                    and p in living
                    and leave is None
                    and taken <= t - 7200 < NIGHT,
                    "late or absent cargo",
                )
                leave, home, carrier = t - 7200, t, p
            elif action == "install":
                require(
                    owner in living and p is None and where == "vane" and home <= t,
                    "invented installation",
                )
                installed = t
            else:
                require(
                    action in ("move", "cast:Dimension Door", "return-from-stop")
                    and p
                    and p == owner,
                    "unexpected change of carrier",
                )
                if action == "cast:Dimension Door":
                    require(
                        any(
                            x[0] == t and x[3] == where and p in x[1:3]
                            for x in r["travel"]
                        ),
                        "unpaid cargo teleport",
                    )
            owner = p
        require(
            [taken, leave, home, installed, carrier]
            == [c[k] for k in ("taken", "departure", "completed", "mounted", "by")],
            "bad cargo summary",
        )
    complete = all(
        t["mounted"] is not None and t["departure"] < NIGHT for t in port["items"]
    )
    independent = bool(relief and relief["delivered"])
    if r["gap"] and not independent:
        require(r["vane"] is None, "unresolved delivery credited")
    else:
        require(r["vane"] is complete, "unproved repair")
    require(
        not complete
        or all(
            v[2] > 0 and v[-1] in ("vane", "square")
            for v in r["slots"]
            if v[0] in living and (not independent or v[0] in relief["couriers"])
        ),
        "unsupported village return",
    )


def distance(p, q, mode):
    return grid.span(grid.diff(p, q), mode)


def first_order(r):
    b = r["battle"]
    stats = {
        "pilot": 3 if b["pilot"] == "wizard" else 2,
        "guide": 3,
        "Sablewing": 12,
        "Darkmantles": 3,
    }
    if b["extra"]:
        stats.update(second=3 if b["extra"] == "wizard" else 2, guard=2)
    rows = []
    for index, k in enumerate(
        ("Sablewing", "Darkmantles", "pilot", "guide", "second", "guard")
    ):
        if k not in stats:
            continue
        v = face(r["seed"], k)
        rows.append(
            {
                "role": k,
                "face": v,
                "mod": stats[k],
                "total": v + stats[k],
                "index": index,
            }
        )
    return sorted(rows, key=lambda t: (-t["total"], t["index"]))


def check_flight(meta, point, mode):
    path = meta["cells"]
    consistent(
        path and point == path[0] and meta["budget"] in (30, 80), "discontinuous flight"
    )
    diagonals = 0
    for left, right in pairwise(path):
        d = [abs(x - y) for x, y in zip(left, right, strict=True)]
        consistent(
            max(d) == 5 and all(v in (0, 5) for v in d) and 0 <= right[2] <= 80,
            "jump in flight",
        )
        diagonals += sum(v == 5 for v in d) >= 2
    cost = 5 * (len(path) - 1 + (diagonals // 2 if mode == "alternating" else 0))
    consistent(cost == meta["feet"] <= meta["budget"], "flight range or carry")
    return path[-1]


def check_fight(r, mode, *, relief=None, horizon=12, examinations=None):
    b = r["battle"]
    c = b["combat"]
    contact = r["reach"]["alert"]
    require(
        bool(c) == (bool(contact) and b["strategy"] != "observe"),
        "missing or unsolicited combat",
    )
    if not c:
        return
    require(type(horizon) is int and horizon in (12, 30), "unknown observation window")
    require(c["order"] == first_order(r) and c["round"] in range(1, horizon + 1), "wrong order")
    health = {t[0]: t[1] for t in c["initial"]}
    temp = {t[0]: t[2] for t in c["initial"]}
    places = {t[0]: t[6] for t in c["initial"]}
    require({k: health[k] for k in MONSTERS} == MONSTERS, "changed defenders")
    require(
        all(t[1] > 0 and not t[3] and not t[4] for t in c["initial"]),
        "invalid combat opener",
    )
    require(temp.get("cleric", 0) == (168 if b["shape"] else 0), "unearned buffer")

    def cells(unit):
        point = places[unit]
        sides = (
            (-5, 0, 5)
            if unit == DRAGON
            else (-10, -5, 0) if unit == "cleric" and temp[unit] else (0,)
        )
        return [
            (point[0] + dx, point[1] + dy, point[2]) for dx in sides for dy in sides
        ]

    def range_of(left, right):
        return min(distance(x, y, mode) for x in cells(left) for y in cells(right))

    jumps = list(relief["jumps"]) if relief else []
    reentered = None
    collisions = set()
    gone = set()
    dead = set()
    blows = []
    spells = []
    shields = []
    turn = 0
    resistance = 4
    legend = 4
    last = -1
    attacks = Counter()
    slots = Counter()
    first = next(e[1] for e in c["tape"] if e[1] is not None)
    require(first in places, "nonparticipant")
    previous = False
    for n, who, kind, *args in c["tape"]:
        if kind == "round":
            require(n == turn + 1 and args[0] == n, "skipped round")
            for t in args[1]:
                require(
                    (health[t[0]], temp[t[0]], t[0] in gone) == (t[1], t[2], t[4]),
                    "reset between rounds",
                )
            turn = n
            continue
        require(n == turn and who in health, "out of round")
        if who == DRAGON and last != turn:
            legend = 4
            last = turn
            previous = False
        if kind == "split":
            require(jumps, "unfunded travel")
            j = jumps.pop(0)
            require(
                args == [j["to"], j["ids"], j["obstructed"]]
                and who == j["ids"][0]
                and j["at"] == b["started"]["at"] + 6 * (n - 1),
                "unmatched return clock",
            )
            if j["to"] != "cove":
                require(who in gone and len(j["ids"]) == 1, "invalid repeated entry")
                actor_positions = {v[0]: v[1] for v in j["occupants"]}
                for k, position in places.items():
                    if health[k] > 0 and k not in gone:
                        consistent(
                            actor_positions.get(k) == position,
                            "missing active occupant",
                        )
                    if k in gone:
                        consistent(k not in actor_positions, "phantom occupant")
                if j["obstructed"]:
                    collisions.add((n, who, sum(j["rolls"])))
                else:
                    reentered = who
        elif kind == "rejoined":
            require(reentered == who == args[0] and who in gone, "unconfirmed arrival")
            consistent(tuple(args[1]) == tuple(relief["point"]), "wrong return point")
            places[who] = args[1]
            gone.remove(who)
            reentered = None
        elif kind == "action":
            actor, name, target, level = args
            require(
                actor == who and health[actor] > 0 and actor not in gone,
                "unavailable action",
            )
            ch = "bonus" if name == "Healing Word" else "main"
            slots[n, actor, ch] += 1
            require(slots[n, actor, ch] == 1, "duplicate action channel")
            if name in (
                "Magic Missile",
                "Vicious Mockery",
                "Polymorph",
                "Healing Word",
            ):
                limit = 120 if name == "Magic Missile" else 60
                consistent(range_of(actor, target) <= limit, "invalid spell range")
            if level is not None:
                spells.append(
                    [b["started"]["at"] + 6 * (n - 1), actor, name, level, ch]
                )
        elif kind == "flight":
            actor, path = args
            require(who == actor and health[actor] > 0, "inactive movement")
            places[actor] = check_flight(path, places[actor], mode)
        elif kind == "legend":
            name, target, left = args
            require(
                who != DRAGON
                and health[DRAGON] > 0
                and legend > 0
                and left == legend - 1,
                "excess legendary action",
            )
            if name == "insects":
                require(not previous, "duplicate cloud before refresh")
                previous = True
                consistent(range_of(DRAGON, target) <= 120, "cloud target")
            legend -= 1
        elif kind == "attack":
            actor, target, name, faces, bias, total, ac, hit = args
            die = (max if bias > 0 else min)(faces)
            require(
                all(1 <= v <= 20 for v in faces)
                and len(faces) == 1 + bool(bias)
                and hit == (die == 20 or die != 1 and total >= ac)
                and actor not in gone
                and target not in gone
                and health[actor] > 0
                and health[target] > 0,
                "invalid hit",
            )
            cap = {"ape": 10, "rend": 10, "basic": 80, "crush": 5}
            consistent(range_of(actor, target) <= cap[name], "invalid attack distance")
            attacks[n, actor, who] += 1
            maximum = (
                3 if actor == DRAGON and actor == who else 2 if actor == "cleric" else 1
            )
            require(attacks[n, actor, who] <= maximum, "unearned extra attack")
            if name == "rend":
                require(actor == DRAGON, "borrowed rend")
        elif kind == "save":
            target, _source, _i, faces, mod, minus, dc, result, auto, bias = args
            require(
                len(faces) == 1 + bool(bias)
                and result == ((max if bias > 0 else min)(faces) + mod - minus >= dc)
                and auto == (target == DRAGON and not result and resistance > 0),
                "changed saving throw",
            )
            resistance -= int(auto)
        elif kind == "shape":
            target, hp, value = args
            require(
                target == "cleric"
                and health[target] == hp
                and value == 168
                and not temp[target],
                "invalid form",
            )
            temp[target] = value
        elif kind == "revert":
            temp[args[0]] = 0
        elif kind == "shield":
            require(
                args[0] == "wizard" and args[2] == args[1] + 5, "ineligible defense"
            )
            shields.append([b["started"]["at"] + 6 * (n - 1), args[0]])
        elif kind == "breath":
            ray, victims, rolls = args
            consistent(not gone.intersection(victims), "off-field target inside line")
            require(
                who == DRAGON
                and len(victims) == len(set(victims)) > 0
                and len(rolls) == 12
                and all(1 <= v <= 8 for v in rolls),
                "wrong breath",
            )
            consistent(
                all(distance(ray["start"], p, mode) <= 60 for p in ray["cells"]),
                "line too long",
            )
        elif kind == "burst":
            name, p, victims, rolls = args
            consistent(
                distance(places[who], p, mode)
                <= (120 if name == "Synaptic Static" else 150),
                "area range",
            )
            expected = {
                k
                for k, hp in health.items()
                if hp > 0
                and k not in gone
                and min(distance(v, p, mode) for v in cells(k)) <= 20
            }
            consistent(expected == set(victims), "sphere coverage mismatch")
            require(
                all(t in MONSTERS for t in victims) and all(1 <= v <= 6 for v in rolls),
                "false area",
            )
        elif kind == "attach":
            target = args[1]
            places[args[0]] = places[target]
        elif kind == "detach":
            target, creature, die, mod, ok = args
            require(ok == (die + mod >= 13), "invalid detachment")
            if ok:
                x, y, z = places[target]
                z += 5
                while any(
                    health[k] > 0
                    and k not in gone
                    and k != creature
                    and pos == [x, y, z]
                    for k, pos in places.items()
                ):
                    z += 5
                places[creature] = [x, y, z]
        elif kind == "hit":
            key, _source, points, x, y, a, z = args
            if _source == "occupied":
                require((n, key, points) in collisions, "unproved collision")
                collisions.remove((n, key, points))
            else:
                consistent(key not in gone, "encounter hit after leaving")
            require(
                x == health[key] > 0
                and a == temp[key]
                and points >= 0
                and y == max(0, x - max(0, points - a))
                and z == max(0, a - points),
                "damage or buffer mismatch",
            )
            health[key] = y
            temp[key] = z
            if key in MONSTERS and y == 0:
                blows.append(key)
        elif kind == "down":
            require(health[args[0]] == 0, "still standing")
        elif kind == "heal":
            target, _, x, y = args
            require(x == health[target] and x <= y, "unfunded healing")
            health[target] = y
        elif kind == "death":
            target, die, hp, ok, bad, deceased, _penalty = args
            require(
                not health[target]
                and hp == int(die == 20)
                and (not deceased or bad >= 3),
                "invalid death save",
            )
            health[target] = hp
            if deceased:
                dead.add(target)
        elif kind == "air" and args[1] >= 6:
            health[args[0]] = 0
            dead.add(args[0])
        elif kind == "left":
            for uid in args[0]:
                require(
                    uid not in gone
                    and health[uid] > 0
                    and (
                        any(
                            uid in x[1:3]
                            and x[3] == "cove"
                            and x[0] == b["started"]["at"] + 6 * (n - 1)
                            for x in r["travel"]
                        )
                        or relief
                        and any(
                            j["to"] == "cove"
                            and uid in j["ids"]
                            and j["at"] == b["started"]["at"] + 6 * (n - 1)
                            for j in relief["jumps"]
                        )
                    ),
                    "unearned departure",
                )
                gone.add(uid)
    require(
        not jumps and reentered is None and not collisions, "incomplete travel history"
    )
    require(
        turn == c["round"] and shields == [v[:2] for v in b["shields"]], "shield ledger"
    )
    elapsed = {x[-1] for x in b["aid"] if x[1] == "heal"}
    require(
        spells
        == [
            x[:5]
            for x in b["charges"]
            if x[-1] not in elapsed and (not b["shape"] or x[-1] != b["shape"]["id"])
        ],
        "missing battle payment",
    )
    require(
        c["slain"] == (DRAGON in blows)
        and c["victory"] == (set(blows) == set(MONSTERS))
        and sorted(c["defeated"]) == sorted(blows),
        "unproved kill or victory",
    )
    require(not b["aid"] or c["victory"], "unresolved field aid")
    rest = {}
    for at, kind, *data in b["aid"]:
        if kind == "medicine":
            helper, patient, die, mod, ok, action = data
            require(ok == (die + mod >= 10), "wrong stabilization")
            if patient in dead:
                # The terminal state cannot establish whether an earlier
                # attempt was legal. Require live evidence and a later death.
                proof = (examinations or {}).get(action)
                require(
                    not ok and proof and proof["actor"] == helper
                    and proof["patient"] == patient and proof["at"] == at
                    and proof["prior"] == [0, False, False] and proof["helperHP"] > 0
                    and 0 <= proof["index"] < len(c["tape"])
                    and any(e[2] == "death" and e[3] == patient and e[8]
                            for e in c["tape"][proof["index"]:]),
                    "treatment without a living patient",
                )
        if kind == "stable":
            target, hours, until = data
            require(
                hours in range(1, 5) and at + hours * 3600 == until,
                "wrong recovery clock",
            )
            rest[target] = until
        if kind == "awake":
            target = data[0]
            require(
                at == rest[target] and health[target] == 0 and target not in dead,
                "invented recovery",
            )
            health[target] = 1
        if kind == "heal":
            _caster, target, ds, restored, identifier = data
            require(
                health[target] == 0
                and restored == sum(ds) + 5
                and identifier in elapsed
                and target not in dead,
                "false help",
            )
            health[target] = restored
    for name, v, buf, _, escaped, _, _ in c["final"]:
        require(
            v == health[name] and buf == temp[name] and escaped == (name in gone),
            "wrong final state",
        )
    require(
        all(t[2] == health[t[0]] for t in r["slots"] if t[0] in health), "roster reset"
    )
    require(b["status"] != "cleared" or c["victory"], "unearned clearance")
