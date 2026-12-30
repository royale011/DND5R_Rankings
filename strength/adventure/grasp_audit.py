"""Independent checks of exit, initiative, prices, visibility, dice and possession."""

import hashlib
import json
from collections import Counter
from itertools import pairwise, product

from . import grid_audit as geom
from . import grid_policy as grid
from . import perch_audit as earlier
from . import vigil_audit as previous
from .field_profiles import require
from .perch_audit import HOME, A, B, D, H, W
from .treasury_account import range_to
from .vigil_audit import BOSS, PILE

BARD = B
STATS = {"Wizard": (-1, 3), "Ref": (1, 2), "Guard": (7, 2), "Barbarian": (9, 2)}


def distance(m, a, b):
    return geom.span(geom.diff(a, b), m)


def dice(seed, tag, count, sides):
    for attempt in range(32):
        raw = json.dumps(
            ["2D/contest-v1", seed, tag, count, sides, attempt], separators=(",", ":")
        ).encode()
        n = int.from_bytes(hashlib.sha256(raw).digest()[:4], "big")
        if n < 2**32 - (2**32 % sides):
            return 1 + n % sides
    raise ValueError("invalid roll")


def reach(m, dragon, original, actor):
    x, y, z = dragon
    cells = ([x + a, y + b, z] for a, b in product((-5, 0, 5), repeat=2))
    cell = min(
        cells,
        key=lambda p: (
            distance(m, p, original),
            sum(d * d for d in geom.diff(p, original)),
            p,
        ),
    )
    grid.consistent(
        distance(m, cell, original) <= 5 and distance(m, actor, cell) <= 5,
        "claw beyond reach",
    )
    return cell


def roll_check(m, seed, trial, config, role, who, boost, rage, point):
    t = trial["turn"]
    prefix = f"grasp/{t}/passenger/B13-gem/1/"
    mod = STATS[role][0]
    bias = int(rage) - int(config["rule"] == "hard")
    r1 = dice(seed, prefix + "check", 1, 20)
    r2 = dice(seed, prefix + "check", 2, 20) if bias else None
    face = (min if bias < 0 else max)(r1, r2) if bias else r1
    extra = dice(seed, prefix + "inspire", 1, 10) if boost and face + mod < 19 else None
    require(
        (
            trial["first"],
            trial["second"],
            trial["face"],
            trial["bias"],
            trial["adv"],
            trial["mod"],
            trial["die"],
            trial["passed"],
        )
        == (r1, r2, face, bias, rage, mod, extra, face + mod + (extra or 0) >= 19)
        and trial["dc"] == 19
        and trial["rollKey"] == prefix
        and trial["cls"] == role
        and trial["who"] == who
        and config["rule"] != "closed",
        "invalid check, die, or eligibility",
    )
    grid.consistent(
        reach(m, trial["dragon"], point, trial["position"]) == trial["point"],
        "invented reach",
    )


def decision(key, f, z, role, who, deadline):
    v = z["briefing"]
    first = z["shore"]["people"]
    loss = max(
        [0]
        + [e[6] - e[7] for e in f["record"]["combat"]["tape"] if e[2:4] == ["hit", B]]
    )
    crew = []
    for k, p in zip((role, "Guard"), first[:2], strict=True):
        crew.append(
            {
                "who": p[0],
                "hp": p[2],
                "athletics": STATS[k][0],
                "canGo": p[1] == "cove" and p[2] > 0,
                "portal": k == "Wizard" and sum(p[8][3:]) > 0,
            }
        )
    lead = max(
        (k for k in crew if k["canGo"]),
        key=lambda x: (x["portal"], x["athletics"], x["hp"]),
    )
    now = v["at"]
    heals = [e for e in z["events"] if e["op"] == "healing"]
    state = v["state"]
    hp = heals[0]["after"] if heals else first[2][2]
    require(
        state["at"] == now
        and state["people"][2][2] == hp
        and now == z["shore"]["at"] + 6
        and v["seats"] == crew
        and v["recommended"] == lead["who"] == who,
        "wrong briefing",
    )
    facts = {
        "pilot": hp,
        "loss": loss,
        "backup": lead["portal"],
        "room": z["defender"]["target"] is not None,
        "known": f["reach"]["discovery"]["finding"] == "loose",
        "time": deadline - now,
        "fit": lead["canGo"],
        "canPay": sum(first[2][8][3:]) >= 2,
    }
    can = (
        all(facts[x] for x in ("room", "known", "fit", "canPay"))
        and deadline - now >= 24
        and hp > 0
    )
    advice = {
        "urgent": can,
        "usual": can and (lead["portal"] or hp > loss),
        "careful": can and lead["portal"] and hp > loss,
    }
    if key[0] == "care":
        u = v["recheck"]
        plan = key[3]
        require(
            facts == v["facts"]
            and v["advice"] == advice
            and not advice["usual"]
            and advice["urgent"]
            and v["style"] == "usual"
            and u["mode"] == plan,
            "inadmissible treatment",
        )
        state = u["state"]
        hp = heals[-1]["after"]
        require(
            u["at"] == state["at"] == now + 6
            and state["people"][2][2] == hp
            and u["facts"] == {**facts, "pilot": hp, "time": facts["time"] - 6}
            and u["advice"] == {"urgent": True, "usual": hp > loss, "careful": False}
            and (z["stage"] == "defer") == (plan == "assess" and hp <= loss),
            "second decision reads the future",
        )
        if z["stage"] == "defer":
            require(
                z["end"] == state
                and not z["departed"]
                and not z["tape"]
                and not z["ready"],
                "unpaid departure",
            )
        return
    style = "usual" if key[3] == "reserve" else "urgent"
    require(
        v["facts"] == facts
        and v["advice"] == advice
        and v["style"] == style
        and (z["stage"] == "defer") != advice[style],
        "unearned knowledge or retroactive choice",
    )
    if z["stage"] == "defer":
        require(
            state == z["end"]
            and not z["tape"]
            and not z["ready"]
            and not z["departed"]
            and not z["back"]
            and not any(e[2].startswith("grasp-") for e in z["entries"]),
            "spurious re-entry",
        )


def timing(m, key, f, p, role, who):
    phase, _, _, _, seed = key
    c = f["record"]["combat"]
    d = p["defender"]
    turn = d["epoch"]
    start = turn["when"]
    require(turn == {"round": c["round"], "when": f["end"]["at"]}, "new time anchor")
    roll = earlier.old.face(seed, "guard" if who == H else "second")
    if role == "Barbarian":
        roll = max(roll, earlier.old.face(seed, "second/advantage"))
    mod = STATS[role][1]
    order = sorted(
        [
            *c["order"],
            {
                "index": 5 if who == H else 4,
                "role": "second",
                "face": roll,
                "mod": mod,
                "total": mod + roll,
            },
        ],
        key=lambda x: (-x["total"], x["index"]),
    )
    roles = [x["role"] for x in order]
    pilot, second, boss = map(roles.index, ("pilot", "second", BOSS))
    require(
        d["release"] == {"order": order, "start": pilot, "dragon": boss},
        "initiative mismatch",
    )
    departed = p["departed"]
    end = departed["at"] if departed else p["end"]["at"]
    visits = list(
        range(start + 6 * (boss < pilot), end + int(not departed or boss < pilot), 6)
    )
    require(
        [v["at"] for v in d["turns"]] == visits
        and all(
            v["round"] == turn["round"] + (v["at"] - start) // 6 for v in d["turns"]
        ),
        "extra or lost turn",
    )
    holds = [e for e in p["entries"] if e[2] == "vigil-hold"]
    require(len(holds) == 1 and holds[0][4] == visits[0], "defender did not act")
    zone = f["end"]["gems"][1][1]
    custody = "vigil-custody/" + zone
    require(holds[0][7] == [[D, zone, zone, None, custody]], "unearned possession")
    # Reuse the earlier flight check on the receipt at acquisition. Later
    # transfers and the actual final ledger are checked separately below.
    owner_at_pickup = {
        **p,
        "end": {"gems": [f["end"]["gems"][0], [D, zone, holds[0][7][0][4]]]},
    }
    point = previous.guard(m, f, owner_at_pickup)
    if not departed:
        return point
    ready = p["ready"]
    armed = [e for e in p["events"] if e["op"] == "ready"]
    require(
        ready["at"] == p["shore"]["at"] + (18 if phase == "care" else 12)
        and ready["willing"] == [B, who]
        and ready["carriers"] == ([B, who] if role == "Wizard" else [B])
        and len(armed) == int(phase != "force")
        and end == ready["at"] + 6 * len(armed),
        "unpaid wait",
    )
    if armed:
        a = armed[0]
        n = turn["round"] + (end - start) // 6
        require(
            a["until"] == end
            and a["at"] == end - 6 * (second > pilot)
            and a["local"] == n - (second > pilot)
            and a["trigger"] == n
            and a["who"] == who,
            "ready expired",
        )
    return point


def consume(key, m, q, f, p, who, role):
    stage = key[0]
    cfg = q["world"]["situation"]["grasp"]
    earlier.paid(
        {
            "actions": p["entries"],
            "debits": p["debits"],
            "initial": f["end"],
            "end": p["end"],
            "record": p,
        }
    )
    events = p["events"]
    tokens = {t[1]: t for t in p["entries"]}
    pays = {t[1]: t for t in p["debits"]}
    budget = p["grasp"]
    grouped = {
        op: [v for v in events if v["op"] == op]
        for op in ("ready", "rage", "inspire", "check", "healing", "step", "close")
    }
    require(
        all(len(z) <= 1 for k, z in grouped.items() if k != "healing"),
        "duplicate resource or attempt",
    )
    h = grouped["healing"]
    hp = p["shore"]["people"][2][2]
    require(
        len(h) == int(hp <= 36) + int(stage == "care" and key[3] != "wait")
        and all(
            v["before"] == (hp if not i else h[0]["after"])
            and v["after"] == min(73, v["before"] + sum(v["dice"]) + 5)
            and v["at"] == p["shore"]["at"] + 6 * (i + 1)
            and len(v["dice"]) == 6
            and v["who"] == B
            for i, v in enumerate(h)
        ),
        "incorrect self-care",
    )
    for e in events:
        if e["op"] == "save":
            continue
        item = tokens[e["id"]]
        require(
            item[0] == (who if e["op"] == "companion-aid" else e["who"])
            and item[4] == item[5] == e["at"],
            "event lacks action",
        )
        if e["op"] in ("healing", "door"):
            rank = e.get("rank", 3)
            require(
                item[2:4]
                == (
                    ["vigil-heal", "bonus"]
                    if e["op"] == "healing"
                    else ["vigil-door", "main"]
                )
                and (rank == 3 if e["op"] == "healing" else rank >= 4),
                "wrong cast",
            )
            before = list(pays[e["id"]][-2])
            before[rank - 1] -= 1
            require(before == pays[e["id"]][-1], "unpaid spell")
    gift = grouped["inspire"]
    rage = grouped["rage"]
    for line, op, actor_id, before in ((gift, "inspire", B, 5), (rage, "rage", who, 4)):
        if not line:
            continue
        x = line[0]
        require(
            x["who"] == actor_id
            and tokens[x["id"]][3] == "bonus"
            and x["before"] == before
            and x["after"] == before - 1,
            "unpaid bonus action",
        )
        if op == "inspire":
            require(
                cfg["song"] and x["to"] == who and x["at"] == p["departed"]["at"],
                "wrong inspiration",
            )
        else:
            require(
                cfg["rage"]
                and role == "Barbarian"
                and x["at"]
                == (
                    grouped["ready"][0]["at"]
                    if grouped["ready"]
                    else grouped["check"][0]["at"]
                ),
                "rage unavailable",
            )
    stock = 4 if key[1] in ("Barbarian", "Alternate") else 0
    require(
        budget
        == {
            "dc": 19,
            "role": role,
            "rider": who,
            "modifier": STATS[role][0],
            "before": [5, stock],
            "after": [5 - len(gift), stock - len(rage)],
        },
        "invented class resource",
    )
    if p["stage"] == "defer":
        return
    if grouped["ready"]:
        a = grouped["ready"][0]
        require(
            a["use"] == cfg["ready"]
            and tokens[a["id"]][2:4]
            == ["grasp-wait" if cfg["rule"] == "closed" else "grasp-ready", "main"],
            "undeclared action",
        )
    for v in grouped["check"]:
        c = tokens[v["id"]]
        require(
            v["who"] == who
            and v["at"] >= p["departed"]["at"]
            and v["turn"] == p["exitRound"] + (v["at"] - f["end"]["at"]) // 6,
            "out of turn",
        )
        roll_check(
            m,
            key[-1],
            v,
            cfg,
            role,
            who,
            bool(gift),
            bool(rage),
            p["defender"]["truth"],
        )
        if "reaction" in v:
            anchor = grouped["ready"][0]
            require(
                anchor["use"]
                and c[2:4] == ["grasp-trigger", "reaction"]
                and v["turn"] == anchor["trigger"]
                and v["at"] == anchor["until"]
                and v["reaction"]
                == {
                    "ticket": "on-arrival/" + anchor["id"],
                    "note": anchor["id"],
                    "at": v["at"],
                }
                and v["position"] == p["departed"]["points"][1],
                "late or free reaction",
            )
        else:
            require(c[2:4] == ["grasp-check", "main"], "free attempt")
        zone = p["ready"]["destination"]
        require(
            c[7]
            == ([[D, zone, zone, "vigil-custody/" + zone, who]] if v["passed"] else []),
            "false transfer",
        )
    require(
        not grouped["step"] or stage in ("field", "care", "side") and cfg["step"],
        "unauthorized sidestep",
    )


def custody(f, p, who, role):
    stage = p["stage"]
    site = f["end"]["gems"][1][1]
    entries = p["entries"]
    require(
        stage in ("installed", "empty", "stranded", "defer")
        and not p["collision"]
        and BOSS not in p["defeated"]
        and not p["rankEligible"],
        "unresolved action sequence",
    )
    require(all(v[2] or v[3] or v[4] for v in p["end"]["people"]), "pending saves")
    away = [x for x in p["end"]["people"] if x[1] not in HOME]
    if p["back"]:
        # A dead passenger cannot grant passage to a living traveller.
        # An abandoned body is a death, not an extra living survivor in the room.
        require(
            all(v[3] for v in away)
            and (
                (not away and len(p["back"]["list"]) == 2)
                or (
                    len(away) == 1 and set(p["back"]["list"] + [away[0][0]]) == {B, who}
                )
            ),
            "unexplained passenger",
        )
    require(
        (stage == "stranded") == (len(away) == 2)
        and (stage in ("empty", "installed")) == bool(p["back"]),
        "unresolved departure",
    )
    home = W if who == H and p["departed"] else H
    moves = [e for e in entries if e[2] == "give"]
    require(
        len(moves) == int(home == W)
        and all(
            e[0] == H
            and e[3] == "free"
            and e[7] == [[A, "cove", "cove", H, W]]
            and e[4] < p["departed"]["at"]
            for e in moves
        ),
        "unsafe first gem",
    )
    success = [v for v in p["events"] if v["op"] == "check" and v["passed"]]
    pickups = [v for v in p["events"] if v["op"] == "lift"]
    falls = [v for v in p["tape"] if v[2] == "dropped" and D in v[5]]
    require(
        len(success) + len(pickups) == len(falls) + int(stage == "installed")
        and (not pickups or success),
        "unsecured pickup",
    )
    claimants = [v["who"] for v in success + pickups]
    require(
        [v[3] for v in falls] == claimants[: len(falls)], "different falling carrier"
    )
    if stage != "installed":
        held = None if success else "vigil-custody/" + site
        require(
            p["end"]["gems"] == [[A, "cove", home], [D, site, held]]
            and not any(e[2] in ("journey", "install") for e in entries),
            "phantom progress",
        )
        return
    carrier = claimants[-1]
    trips = [e for e in entries if e[2] == "journey"]
    depart = trips[0][4]
    require(
        p["back"]["at"] <= depart < earlier.old.NIGHT
        and all(e[4:7] == [depart, depart + 8400, "square"] for e in trips)
        and p["end"]["gems"] == [[A, "vane", None], [D, "vane", None]],
        "bad deadline or delivery",
    )
    for k, person in ((A, home), (D, carrier)):
        steps = [(e[2], x[1:]) for e in entries for x in e[7] if x[0] == k]
        require(
            steps[-3:]
            == [
                ("journey", ["cove", "square", person, person]),
                ("move", ["square", "vane", person, person]),
                ("install", ["vane", "vane", person, None]),
            ],
            "absent install",
        )
    require(
        any(
            e[2] == "vigil-door" and [D, site, "cove", carrier, carrier] in e[7]
            for e in entries
        ),
        "missing sapphire on return",
    )


def verify(m, key, q, item):
    phase, seat, team, _style, seed = key
    if "first" not in item:
        require(phase == "field", "truncated contact")
        before = item["prior"]
        a = item["after"]
        require(before["seed"] == seed and not before["faults"], "invalid first trip")
        if a is None:
            require(
                before["stop"] != "returned"
                or before["last"]["stage"] == "shore-alert",
                "unresolved hand",
            )
        else:
            earlier.fight(m, q, item)
            earlier.paid(a)
            require(
                a["stage"] in ("installed", "lair", "split"), "unsupported first ending"
            )
            if a["stage"] == "installed":
                earlier.receipts(m, item)
        return
    first = item["first"]
    data = first["prior"]
    f = first["after"]
    z = item["after"]
    cls = "Barbarian" if seat == "Alternate" else seat
    who = H if team == "guard" else W
    role = "Guard" if who == H else cls
    require(
        data["seed"] == seed == q["world"]["seed"]
        and data["initial"]["roster"] == [cls, "Guard", "Bard", "Guide"]
        and not data["faults"]
        and data["stop"] == "returned"
        and data["next"]["shared"]["feet"] == [-215, -380, 0]
        and not data["next"]["relay"]
        and data["last"]["stage"] == "hand-contact"
        and f["stage"] == "departed",
        "unequal information",
    )
    earlier.fight(m, q, first)
    earlier.paid(f)
    previous.knowledge(m, (phase, False, "hand", "secure", seed), q, item)
    point = timing(m, key, f, z, role, who)
    if phase in ("field", "care", "side"):
        decision(key, f, z, cls, who, data["night"])
    consume(key, m, q, f, z, who, role)
    if z["stage"] == "foot-stop":
        require((phase, key[3]) == ("escape", "foot"), "unexpected local stop")
        foot(m, z, who)
    else:
        custody(f, z, who, role)
    combat(m, key, f, z, point, who, role)


def combat(m, key, f, p, dragon, who, role):
    if not p["departed"]:
        return
    caster = p["departed"]
    place = caster["to"]
    points = {v[0]: v[-1] for v in f["record"]["combat"]["final"]}
    points[BOSS] = dragon
    riders = [B, who]
    landing = (
        [[150, 110, 0], [155, 110, 0]]
        if place == PILE
        else [[160, 90, 0], [165, 90, 0]]
    )
    if (key[0] == "side" or key[3] == "west") and place == PILE:
        landing[1] = [145, 110, 0]
    check = p["defender"]
    actions = {e[1]: e for e in p["entries"]}
    portal = [v for v in p["events"] if v["op"] == "door"]
    require(
        place == check["target"]
        and portal == [e for e in (caster, p["back"]) if e]
        and caster["who"] == B
        and caster["list"] == riders,
        "wrong passenger or destination",
    )
    grid.consistent(
        landing == caster["points"] and caster["start"] == previous.BANK,
        "invented landing",
    )
    for e in portal:
        src = e["start"]
        target = e["points"]
        offset = geom.diff(src, target[0])
        grid.consistent(
            offset == e["offset"]
            and geom.span(offset, m) == e["feet"] <= 500
            and (len(target) == 1 or distance(m, *target) == 5),
            "wrong teleport",
        )
        require(
            all(
                [i, e["from"], e["to"], None, None] in actions[e["id"]][-1]
                for i in e["list"]
            ),
            "missing traveller",
        )
    start = f["end"]["at"]
    epoch = f["record"]["combat"]["round"]
    loss = set()
    flight = Counter()
    turn = None
    owners = set()
    attacks = Counter()
    stock = 4
    moving = [v for v in p["events"] if v["op"] in ("close", "step")]
    checks = [v for v in p["events"] if v["op"] == "check"]
    shields = []
    alive = False
    rage_event = next((v for v in p["events"] if v["op"] == "rage"), None)
    decided = next((v for v in p["events"] if v["op"] == "ready"), None)
    raging = bool(rage_event and decided)
    first_round = None
    for n, owner, op, *x in p["tape"]:
        now = start + 6 * (n - epoch)
        if op == "round":
            require(first_round is None or first_round + 1 == n, "skipped rounds")
            first_round = n
            for k, _, _, _, gone, _, pos in x[1]:
                if k in points and not gone and not k.startswith("mantle-"):
                    grid.consistent(points[k] == pos, "unpaid movement")
                points[k] = pos
            continue
        require(first_round == n and owner, "off-turn receipt")
        if op == "return-to-room":
            require(
                not alive
                and x == [caster["id"], place, riders]
                and now == caster["at"],
                "unfunded return",
            )
            points.update(zip(riders, landing, strict=True))
            alive = True
        require(alive, "out-of-room activity")
        if owner == BOSS and turn != n:
            turn = n
            stock = 4
            require(
                not any(t["round"] == n for t in check["turns"]),
                "repeated monster turn",
            )
        if op == "grasp-step":
            actor, path = x
            move = moving.pop(0)
            grid.consistent(
                actor == owner == move["who"]
                and path[0] == points[actor]
                and move["at"] == now
                and all(
                    max(map(abs, geom.diff(a, b))) == 5 and not earlier.wall(b)
                    for a, b in pairwise(path)
                )
                and distance(m, path[-1], points[who if actor == B else B]) <= 5,
                "walking through a barrier or losing contact",
            )
            if actor == B:
                grid.consistent(
                    path == [move["from"], move["to"]] == [[150, 110, 0], [150, 115, 0]]
                    and move["feet"] == 5
                    and points[who] == move["mate"]
                    and move["dragon"] == points[BOSS]
                    and range_to(m, points[BOSS], points[who]) <= 5
                    and range_to(m, points[BOSS], path[0])
                    < range_to(m, points[BOSS], path[-1])
                    <= 10,
                    "unsupported sidestep",
                )
            else:
                grid.consistent(
                    path
                    == move["path"]
                    == [[155, 110, 0], [155, 105, 0], [150, 105, 0]]
                    and move["spent"] == 10 <= move["budget"],
                    "wrong reach movement",
                )
            points[actor] = path[-1]
        elif op == "flight":
            ident, track = x
            require(ident == owner, "travel outside turn")
            points[ident] = earlier.old.check_flight(track, points[ident], m)
            earlier.path_ok(ident, track)
            flight[n, ident] += track["feet"]
            grid.consistent(
                flight[n, ident] <= track["budget"] == (80 if ident == BOSS else 30),
                "budget reset",
            )
        elif op == "attach":
            points[x[0]] = points[x[1]]
        elif op == "breath":
            ray, targets, ds = x
            grid.consistent(
                len(ds) == 12
                and len(targets) == len(set(targets)) > 0
                and all(points[k] in ray["cells"] for k in targets)
                and all(distance(m, ray["start"], cell) <= 60 for cell in ray["cells"]),
                "breath geometry",
            )
            require(not attacks[n] and owner == BOSS, "reused action")
            attacks[n] = 3
        elif op == "legend":
            require(
                owner != BOSS and (n, owner) not in owners and 0 <= x[2] == stock - 1,
                "extra legendary action",
            )
            owners.add((n, owner))
            stock -= 1
        elif op == "attack" and x[0] == BOSS and x[2] == "rend":
            if owner == BOSS:
                attacks[n] += 1
                require(attacks[n] <= 3, "excess attacks")
            else:
                require((n, owner) in owners, "unpaid reaction")
            grid.consistent(
                range_to(m, points[BOSS], points[x[1]]) <= 10, "attack out of reach"
            )
        elif op == "shield":
            require(
                not (
                    owner == B
                    and now == caster["at"]
                    and checks
                    and "reaction" in checks[0]
                ),
                "reaction already used",
            )
            shields.append([now, x[0], 1])
        elif (
            op == "save"
            and x[0] == who
            and role == "Barbarian"
            and x[2] == 1
            and x[1] in ("breath", "insects")
        ):
            require(len(x[3]) == 2 and x[-1] == 1, "Danger Sense missing")
        elif op == "expire":
            require(
                owner == who
                and rage_event
                and n == (decided["local"] if decided else checks[0]["turn"]) + 1,
                "unexpected duration",
            )
            raging = False
        elif op == "resist":
            person, source, physical, acid, final = x
            require(
                person == who
                and role == "Barbarian"
                and rage_event
                and (
                    raging
                    or not decided
                    and checks[0]["turn"] <= n <= checks[0]["turn"] + 1
                )
                and source in ("rend", "crush")
                and final == acid + physical // 2
                and 0 <= acid <= 16
                and physical > 0,
                "invalid resistance",
            )
        elif op == "down":
            loss.add(x[0])
            if x[0] == who:
                raging = False
        elif op == "dropped":
            require(x[0] in loss, "drop without a fall")
            loss.remove(x[0])
        elif op == "left":
            b = p["back"]
            require(
                now == b["at"]
                and b["list"] == x[0]
                and b["who"] in p["ready"]["carriers"]
                and (b["who"] != B or now >= caster["at"] + 6),
                "no valid return",
            )
            grid.consistent(
                b["start"] == points[b["who"]]
                and (len(x[0]) == 1 or distance(m, points[B], points[who]) <= 5),
                "failed boarding",
            )
            alive = False
    require(
        not moving
        and not loss
        and shields == p["shields"]
        and alive == (p["stage"] in ("stranded", "foot-stop")),
        "unresolved second trip",
    )
    if checks:
        v = checks[0]
        position = next(
            (e["path"][-1] for e in p["events"] if e["op"] == "close"), landing[1]
        )
        grid.consistent(
            v["position"] == position and v["dragon"] == dragon, "different grip"
        )
        if "reaction" in v:
            require(
                not any(
                    t[0] == v["turn"] and t[1] == B and t[2] == "shield"
                    for t in p["tape"]
                ),
                "second reaction",
            )


def foot(m, z, who):
    visits = {e["id"]: e for e in z["events"]}
    (check,) = [e for e in visits.values() if e["op"] == "check"]
    (avoid,) = [e for e in visits.values() if e["op"] == "disengage"]
    steps = [e for e in visits.values() if e["op"] == "walk"]
    entries = {x[1]: x for x in z["entries"]}
    require(
        not z["back"]
        and "reaction" in check
        and check["passed"]
        and len([e for e in visits.values() if e["op"] == "door"]) == 1
        and entries[avoid["id"]][:4] == [who, avoid["id"], "grasp-disengage", "main"]
        and not any(e[2] == "journey" for e in z["entries"]),
        "unearned local exit",
    )
    position = [155, 110, 0]
    for i, step in enumerate(steps):
        begin, end = earlier.NODES[6 - i], earlier.NODES[5 - i]
        actual = entries[step["id"]]
        grid.consistent(
            0 <= i < 6
            and step["from"] == begin
            and step["to"] == end
            and step["origin"] == position
            and step["end"] == earlier.POS[end]
            and not earlier.wall(earlier.POS[end])
            and distance(m, position, earlier.POS[end]) == 5
            and step["paid"] == 5 * (i + 1) <= avoid["budget"],
            "hidden movement cost",
        )
        require(
            actual[:7]
            == [
                who,
                step["id"],
                "grasp-walk",
                "movement",
                avoid["at"],
                avoid["at"],
                end,
            ]
            and [who, begin, end, None, None] in actual[-1]
            and [D, begin, end, who, who] in actual[-1],
            "gem did not travel with its holder",
        )
        position = earlier.POS[end]
    end = earlier.NODES[6 - len(steps)]
    member = next(e for e in z["end"]["people"] if e[0] == who)
    require(
        member[1] == end == z["end"]["gems"][1][1]
        and z["end"]["at"] == avoid["at"]
        and z["end"]["gems"][1][2] == (who if member[2] else None),
        "spurious escape or cargo",
    )
