"""Reconstruct B13 positions after moving, including the point from which a mantle detaches."""

from collections import Counter

from . import contest_audit as check
from . import contest_scores, grid_policy
from .chain_catalog import require
from .lane_audit import selection
from .validation import digest


def geometry(mode, key, row):
    check.check_trip(row, mode)
    b = row["battle"]
    c = b["combat"]
    if not c:
        return
    if not any(t[2] == "sidestep" for t in c["tape"]):
        check.check_fight(row, mode)
        return
    valid = grid_policy.consistent
    require(c["order"] == check.first_order(row) and 0 < c["round"] <= 12, "changed initiative")
    hp = {v[0]: v[1] for v in c["initial"]}
    temporary = {v[0]: v[2] for v in c["initial"]}
    places = {v[0]: v[6] for v in c["initial"]}
    home = places.copy()
    require({k: hp[k] for k in check.MONSTERS} == check.MONSTERS, "defenders")
    big = bool(b["shape"])
    dead = set()
    away = set()
    riding = {}
    stepped = set()
    alarms = set()

    def cells(id):
        point = places[id]
        sides = (-5, 0, 5) if id == check.DRAGON else (-10, -5, 0) if id == "cleric" and big else (0,)
        return {(point[0] + x, point[1] + y, point[2]) for x in sides for y in sides}

    def measure(a, b):
        return min(check.distance(p, q, mode) for p in cells(a) for q in cells(b))

    count = Counter()
    breaths = 0
    aided = False

    def care():
        nonlocal aided
        if aided:
            return
        schedule = {}
        for when, kind, *data in b["aid"]:
            if kind == "stable":
                target, hours, due = data
                require(1 <= hours <= 4 and when + hours * 3600 == due, "stability timer")
                schedule[target] = due
            elif kind == "awake":
                target = data[0]
                require(
                    schedule.get(target) == when and not hp[target] and target not in dead, "early awakening"
                )
                hp[target] = 1
            elif kind == "heal":
                caster, target, ds, restored, receipt = data
                require(
                    not hp[target]
                    and target not in dead
                    and restored == sum(ds) + 5
                    and any(v[-1] == receipt and v[1] == caster for v in b["charges"]),
                    "unpaid recovery",
                )
                hp[target] = restored
        aided = True

    for r, who, kind, *args in c["tape"]:
        if kind == "round":
            for name, h, t, d, g, _, pos in args[1]:
                valid(pos == places[name], "round position")
                require(h == hp[name] and t == temporary[name] and not g, "round reset")
        elif kind == "flight":
            unit, path = args
            require(unit == who and hp[who] > 0, "unearned movement")
            places[unit] = check.check_flight(path, places[unit], mode)
        elif kind == "sidestep":
            unit, v = args
            require(v["back"] or who == unit and breaths > 0 and hp[unit] > 0, "preemptive flight")
            valid(
                v["src"] == places[unit]
                and check.distance(v["src"], v["to"], mode)
                == v["used"]
                == v["cost"]["feet"]
                == 5
                <= v["budget"]
                and v["beforeMove"] == 0,
                "unpaid sidestep",
            )
            if v["back"]:
                require(
                    unit in stepped and v["to"] == home[unit] and not any(hp[t] for t in check.MONSTERS),
                    "early or misplaced return",
                )
                care()
                require(hp[unit] > 0, "incapable return")
                stepped.discard(unit)
            else:
                require(unit not in stepped and v["pressure"] < v["before"], "no visible reason")
                selection(row, unit, r, v["selection"])
                require(v["selection"]["chosen"] == ",".join(map(str, v["to"])), "wrong endpoint")
            expected = v["to"] if v["valid"] and hp[unit] else v["src"]
            valid(v["at"] == expected, "moved through obstacle")
            for foe, reach, start, end in v["actual"]:
                if foe in riding:
                    continue
                valid(start == measure(foe, unit), "before reach")
                if start <= reach < end and v["valid"]:
                    require((r, foe, unit) in alarms, "unchecked reaction")
            places[unit] = expected
            for foe, host in riding.items():
                if host == unit:
                    places[foe] = expected
            if expected != v["src"] and not v["back"]:
                stepped.add(unit)
            if v["valid"]:
                valid(
                    not any(
                        cells(other) & cells(unit)
                        for other in hp
                        if hp[other] > 0 and other != unit and other not in riding
                    ),
                    "overlapping landing",
                )
        elif kind == "parting":
            foe, unit, before, _after = args
            require(before == places[unit] and (r, foe, unit) not in alarms, "wrong trigger")
            alarms.add((r, foe, unit))
        elif kind == "attack":
            actor, target, name, ds, bias, total, ac, hit = args
            die = (min if bias < 0 else max)(ds)
            require(
                hp[actor] > 0
                and hp[target] > 0
                and len(ds) == 1 + int(bias != 0)
                and hit == (die == 20 or die != 1 and total >= ac),
                "hit",
            )
            valid(
                measure(actor, target) <= {"ape": 10, "rend": 10, "basic": 80, "crush": 5}[name],
                "post-move reach",
            )
            count[r, who, actor] += 1
            require(
                count[r, who, actor]
                <= (3 if who == actor == check.DRAGON else 2 if actor == "cleric" else 1),
                "extra attack",
            )
        elif kind == "shape":
            big = True
            temporary[args[0]] = args[2]
        elif kind == "revert":
            big = False
            temporary[args[0]] = 0
        elif kind == "burst":
            name, center, targets, _ = args
            valid(
                check.distance(places[who], center, mode) <= (150 if name == "Fireball" else 120),
                "sphere range",
            )
            affected = {
                k for k in hp if hp[k] > 0 and min(check.distance(p, center, mode) for p in cells(k)) <= 20
            }
            valid(affected == set(targets), "sphere coverage")
        elif kind == "breath":
            line, targets, ds = args
            breaths += 1
            require(who == check.DRAGON and len(ds) == 12 and len(set(targets)) == len(targets), "breath")
            area = set(map(tuple, line["cells"]))
            valid(
                tuple(line["start"]) in cells(who)
                and all(check.distance(line["start"], p, mode) <= 60 for p in area),
                "breath reach",
            )
            valid(all(cells(k) & area for k in targets), "uncovered victim")
        elif kind == "attach":
            foe, target, _ = args
            riding[foe] = target
            places[foe] = places[target]
        elif kind == "detach":
            target, foe, die, mod, ok = args
            require(ok == (die + mod >= 13) and riding[foe] == target, "wrong host")
            if ok:
                riding.pop(foe)
                x, y, z = places[target]
                z += 5
                while any(k != foe and hp[k] > 0 and places[k] == [x, y, z] for k in hp):
                    z += 5
                places[foe] = [x, y, z]
        elif kind == "hit":
            id, _, damage, x, y, t, u = args
            require(
                x == hp[id]
                and t == temporary[id]
                and y == max(0, x - max(0, damage - t))
                and u == max(0, t - damage),
                "damage",
            )
            hp[id] = y
            temporary[id] = u
            if not y:
                riding.pop(id, None)
        elif kind == "heal":
            id, _, was, now = args
            require(hp[id] == was <= now, "healing")
            hp[id] = now
        elif kind == "death":
            id, die, new, ok, _bad, lost, _ = args
            require(hp[id] == 0 and new == int(die == 20), "death")
            hp[id] = new
            if lost:
                dead.add(id)
        elif kind == "air" and args[1] >= 6:
            hp[args[0]] = 0
            dead.add(args[0])
        elif kind == "left":
            away.update(args[0])
    care()
    require(all(h == hp[k] and t == temporary[k] for k, h, t, *_ in c["final"]), "different final party")
    require(not row["vane"] or not stepped, "delivery before return")
    require(all((not hp[k]) == (k in c["defeated"]) for k in check.MONSTERS), "defeated")
    require(all(places[t[0]] == t[6] for t in c["final"]), "final positions")
    require(not away, "unexpected split in clearance test")


def measure(label, side, q, x):
    require(
        x["rankEligible"] is False and q["world"]["seed"] == x["seed"] and x["battle"]["strategy"] == "clear",
        "wrong opening",
    )
    check.check_start(x, q)
    check.check_items(x)
    check.check_payment(x)
    b = x["battle"]
    c = b["combat"]
    tape = c["tape"] if c else []
    ties = Counter()
    for n, owner, k, *args in tape:
        if k == "tied":
            _id, scope, pick = args
            selection(x, owner, n, pick)
            ties[scope] += 1
    moves = [e[4] for e in tape if e[2] == "sidestep"]
    partial = contest_scores.measure(x)
    return {
        "arm": label,
        "side": side,
        "grid": x["mode"],
        "seed": x["seed"],
        "start": digest(
            [x["approach"], x["opening"], x["ready"], x["travel"][:2], c and c["initial"], c and c["order"]]
        ),
        "fight": int(bool(c)),
        "steps": sum(not v["back"] for v in moves),
        "return": sum(v["back"] for v in moves),
        "stepped": int(bool(moves)),
        "ties": sum(ties.values()),
        "rays": ties["breath"],
        "parting": sum(t[2] == "parting" for t in tape),
        "target": int(any(ties.values())),
        "breath": sum(t[2] == "breath" for t in tape),
        "struck": sum(len(t[4]) for t in tape if t[2] == "breath"),
        "cleared": int(bool(c and c["victory"])),
        "slain": int(partial["pirates"]["score"] == 100),
        "vane": int(x["vane"] is True),
        "unknown": int(x["vane"] is None),
        "dead": sum(row[3] for row in x["slots"]),
        "fire": len(x["victims"]),
        "witness": digest(x),
    }
