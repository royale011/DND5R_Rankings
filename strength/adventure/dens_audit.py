"""Replay turn order, effects and cargo without borrowing a successful branch."""

from collections import Counter

from . import dens_grid as grid
from . import dens_survey as survey
from . import grasp_audit as previous
from .dens_grid import COVE, GATE, TRACK, WATCH, ZONES, span, water
from .field_profiles import require
from .grid_policy import consistent
from .perch_audit import A, B, D, G, H, W
from .vigil_audit import BOSS

COHORTS = {
    "vault-pirate": (4, 5),
    "vault-mage": (2, 2),
    "vault-assassin": (1, 10),
    "cave-pirate": (6, 5),
    "cave-captain": (2, 7),
    "cave-crocodile": (1, -1),
}
FUNGUS = ["den-0", "den-1"]


def initiative(pre, r, seed, who):
    release = pre["defender"]["release"]["order"]
    slots = {a["role"]: (-a["total"], a["index"]) for a in release}
    initial = slots["second"]
    slots[who] = initial
    slots[B] = slots["pilot"]
    for j in range(3):
        slots[f"mantle-{j}"] = (*slots["Darkmantles"], j)
    first = r["begin"]
    rank = (first, *initial)
    permit = {}
    for event in r["record"]:
        n = event["n"]
        when = r["start"] + 6 * (n - first)
        require(
            event["t"] == when and first <= n <= r["endRound"], "action clock mismatch"
        )
        if event["op"] == "join":
            face = previous.dice(seed, "dens/join", 1, 20)
            require(
                event["face"] == face
                and event["total"] == face + 4
                and event["at"] == event["t"]
                and WATCH <= event["index"],
                "free surprise",
            )
            for j, name in enumerate(FUNGUS):
                slots[name] = (-face - 4, 6, j)
                permit[name] = max(rank, (n, *slots[name]))
        if event["op"] == "alert":
            for x in event["arrivals"]:
                name = x["role"]
                count, bonus = COHORTS[name]
                face = previous.dice(seed, "dens/join/" + name, 1, 20)
                require(
                    x["die"] == face
                    and x["mod"] == bonus
                    and x["index"] == 7 + list(COHORTS).index(name)
                    and x["total"] == face + bonus,
                    "unearned reinforcement",
                )
                for j in range(count):
                    slots[name + "/" + str(j)] = (-x["total"], x["index"], j)
        if event["op"] == "turn":
            actor = event["who"]
            require(
                actor in slots and rank < (n, *slots[actor]),
                "out-of-order action or repeated turn",
            )
            rank = (n, *slots[actor])
    turns = Counter((v["n"], v["who"]) for v in r["record"] if v["op"] == "turn")
    for v in r["record"]:
        if v["op"] == "join":
            for k in FUNGUS:
                for n in range(v["n"], r["endRound"] + 1):
                    expected = permit[k] <= (n, *slots[k]) <= rank and (
                        n,
                        *slots[k],
                    ) > (v["n"], *initial)
                    require(
                        turns[n, k] == int(expected),
                        "missing or premature B12 combatant",
                    )
    require(not turns[first, who], "unused fraction of a past turn")
    for n, owner, action, *parts in r["tape"]:
        if action == "round":
            continue
        require(turns[n, owner] == 1, "event outside initiative")
    return turns


def crossings(m, r, pre, who, seed, cfg, tx):
    phase = pre["grasp"]["role"]
    i = ZONES.index(pre["end"]["gems"][1][1])
    require(0 <= i <= GATE, "did not start at the actual local position")
    actor = next(x for x in pre["end"]["people"] if x[0] == who)
    require(actor[1] == ZONES[i], "actor did not reach handoff")
    pace = 40 if phase == "Barbarian" else 30
    count = pre["grasp"]["after"][1] if phase == "Barbarian" else 0
    dash = {q[4] for q in tx.values() if q[0] == who and q[2] == "dash"}
    move = 0
    odd = 0
    budget = 0
    exited = False
    safe = False
    torch = False
    lamp = False
    trace = []
    used = set()
    expected = []
    observed = []
    grafted = False
    for event in r["record"]:
        n = event["n"]
        at = event["t"]
        op = event["op"]
        if op == "turn":
            acting = event["who"]
            if acting == who:
                consistent(event["place"] == i and not exited, "double location")
                odd = move = 0
                safe = False
                budget = pace * (1 + int(at in dash))
                if (
                    water(TRACK[i])
                    and not grafted
                    and not any(
                        v[0] == n and v[2:4] == ["death", who] and v[8]
                        for v in r["tape"]
                    )
                ):
                    expected.append((n, "start", i))
                move += sum(
                    pace // 2
                    for e in tx.values()
                    if e[0] == who and e[2] == "perch-rise" and e[4] == at
                )
        if op == "absorb" and not event["pass"]:
            grafted = True
        if op == "escape" and event["pass"]:
            grafted = False
        if op == "rage":
            require(
                phase == "Barbarian"
                and event["before"] == count
                and 0 <= event["after"] <= count
                and event["until"] == n + 1,
                "incorrect Rage",
            )
            if event["pounce"]:
                require(event["after"] == count - 1, "renewal is not a new Rage")
                budget += pace // 2
            count = event["after"]
        if op == "disengage":
            safe = True
        if op == "torch":
            require(
                cfg["sight"] == "torch"
                and event["lightUntil"] > at
                and (i == GATE or lamp),
                "unpaid light",
            )
            torch = lamp = True
        if op == "douse":
            require(i == 45 and torch and event["memoryEnd"] == 51, "invented path")
            consistent(
                all(
                    span(m, TRACK[45], p) <= 40
                    and grid.segment(tuple(TRACK[45]), tuple(p))
                    for p in TRACK[46:52]
                ),
                "mapping through a wall",
            )
            torch = False
        if op == "hide":
            require(
                i == 45 and lamp and not torch and cfg["posts"] != "run",
                "unearned concealment",
            )
            require(
                event["ds"]
                == [
                    previous.dice(seed, "dens/cover", k + 1, 20)
                    for k in range(1 + abs(event["bias"]))
                ],
                "stealth stream",
            )
            face = (max if event["bias"] > 0 else min)(event["ds"])
            require(
                event["dc"] == (event["total"] if event["total"] >= 15 else None)
                and event["total"] == face + event["mod"],
                "invented hidden status",
            )
        if op == "walk":
            key = event["key"]
            x = tx[key]
            j = i + 1
            require(
                acting == who and not grafted and j == event["i"] and key not in used,
                "teleport or restrained movement",
            )
            used.add(key)
            require(
                x[:7] == [who, key, "dens-walk", "movement", at, at, ZONES[j]]
                and [who, ZONES[i], ZONES[j], None, None] in x[7]
                and [D, ZONES[i], ZONES[j], who, who] in x[7],
                "missing owner or gem move",
            )
            cost, left = grid.price(m, TRACK[i], TRACK[j], odd)
            cost += 5 * int(water(TRACK[j]))
            move += cost
            consistent(
                event["debt"] == odd
                and event["cost"] == {"feet": cost, "carry": left}
                and event["paid"] == move <= event["budget"] <= budget
                and event["safe"] == safe,
                "price, Dash, carry, or disengage changed",
            )
            if water(TRACK[j]) and not water(TRACK[i]):
                expected.append((n, "enter", j))
            if 5 <= j <= 45:
                require(
                    event["vision"] == "torch" and torch,
                    "movement through unknown darkness",
                )
            odd = left
            i = j
            trace.append(i)
        if op == "acid":
            key = f"{n}/acid/{event['cause']}/{who}"
            require(
                event["ds"] == [previous.dice(seed, key, k, 10) for k in (1, 2)]
                and event["at"] == i
                and water(TRACK[i]),
                "unearned acid damage",
            )
            observed.append((n, event["cause"], i))
        if op == "coast":
            require(i == COVE and at == r["escapedAt"], "premature exit")
            exited = True
    require(
        i == r["index"] and len(used) == sum(e[2] == "dens-walk" for e in tx.values()),
        "unmatched movement",
    )
    require(observed == expected, "unaccounted acid entry or turn start")
    if phase == "Barbarian":
        require(next(v for v in r["party"] if v[0] == who)[-1] == count, "unpaid Rage")
    return trace


def fungi(m, r, who, seed, cfg):
    bodies = {
        f"den-{i}": [x * 5, y * 5, 0] for i, (x, y) in enumerate(grid.MAP["sentries"])
    }
    armed = dict.fromkeys(bodies, True)
    seen = set()
    poison = set()
    held = None
    opportunities = set()
    turns = set()
    actions = set()
    bonuses = set()
    slams = Counter()
    for v in r["record"]:
        n = v["n"]
        op = v["op"]
        if op == "turn":
            current = v["who"]
            if current in bodies:
                opportunities.discard(current)
        if op == "join":
            p = TRACK[v["index"]]
            consistent(
                v["spotters"]
                == [k for k, t in bodies.items() if grid.visible(m, t, 2, p, 60)]
                and v["spotters"],
                "through a wall",
            )
            seen.add(n)
        if v.get("id") not in bodies:
            continue
        k = v["id"]
        t = bodies[k]
        require(
            seen and v["base"] == t and cfg["fungi"] != "off", "station before warning"
        )
        token = (n, k)
        if op == "start":
            require(token not in turns and current == k, "duplicate monster")
            turns.add(token)
            poison.discard(k)
            roll = (
                None
                if armed[k]
                else previous.dice(seed, f"dens/{n}/{k}/recharge/carrier", 1, 6)
            )
            armed[k] = roll is None or roll >= 5
            require(
                v["charged"] == armed[k] and v["recharge"] == roll, "unpaid recharge"
            )
        if op == "advance":
            trial = v["trail"]
            path = trial["cells"]
            cost, left = grid.travel(m, path, 2)
            consistent(
                token in turns
                and path[0] == t
                and cost == trial["feet"] <= 40 == trial["budget"]
                and left == trial["carry"]
                and not trial["cut"]
                and all(
                    not water(cell) and tuple(v["runner"]) not in grid.squares(step, 2)
                    for step in path
                    for cell in grid.squares(step, 2)
                ),
                "unstable patrol",
            )
            bodies[k] = path[-1]
        if op in ("absorb", "escape", "bomb"):
            die = {"bomb": "spore/save", "absorb": "graft/save", "escape": "escape"}[op]
            dice = [
                previous.dice(seed, f"dens/{n}/{k}/{die}/carrier", i + 1, 20)
                for i in range(1 + abs(v["bias"]))
            ]
            require(
                dice == v["rolls"]
                and v["pass"]
                == ((max if v["bias"] > 0 else min)(dice) + v["bonus"] >= 15),
                "incorrect save or escape",
            )
        if op == "absorb":
            require(current == k and token not in bonuses and not held, "double graft")
            bonuses.add(token)
            consistent(
                grid.visible(m, t, 2, v["runner"], 5)
                and tuple(v["to"]) in grid.squares(t, 2),
                "long graft",
            )
            if not v["pass"]:
                held = k
        if op == "escape":
            require(held == k and current == who, "free escape")
            if v["pass"]:
                held = None
        if op == "bomb":
            require(current == k and token not in actions and armed[k], "reused action")
            actions.add(token)
            armed[k] = False
            consistent(
                v["center"] == v["runner"]
                and grid.visible(m, t, 2, v["center"], 60)
                and not v["others"]
                and v["immune"]
                == [
                    name
                    for name, u in bodies.items()
                    if grid.visible(m, u, 2, v["center"], 20)
                ],
                "sphere, origin, sight, immunity",
            )
            damage = [
                previous.dice(seed, f"dens/{n}/{k}/spore/harm/carrier", i, 6)
                for i in range(1, 9)
            ]
            require(
                v["bias"] == -int(bool(held))
                and v["ds"] == damage
                and v["damage"] == sum(damage) // (1 + int(v["pass"])),
                "bad shared effect",
            )
            if not v["pass"]:
                poison.add(k)
        if op == "slam":
            consistent(grid.visible(m, t, 2, v["runner"], 10), "slam range")
            if v["channel"] == "opportunity":
                require(k not in opportunities and current == who, "extra reaction")
                opportunities.add(k)
            else:
                require(
                    token not in actions and current == k and slams[token] < 2,
                    "third attack",
                )
                slams[token] += 1
            raw = v["rolls"]
            high = (max if v["bias"] > 0 else min)(raw)
            hit = high == 20 or high != 1 and high + 7 >= v["ac"]
            require(
                hit == v["hit"]
                and v["damage"]
                == (
                    (sum(v["club"]) + 4) // (1 + int(v["rage"])) + sum(v["decay"])
                    if hit
                    else 0
                ),
                "mixed damage",
            )
    require(
        len(seen) == int(r["watch"]["activation"] is not None)
        and set(r["watch"]["poison"]) == poison
        and r["watch"]["grafted"] == held,
        "unresolved spores",
    )


def battle(m, r, pre, who):
    units = {x[0]: x for x in pre["state"]}
    hp = {x[0]: x[2] for x in pre["end"]["people"]}
    room = {B, who}
    cells = {k: v[-1] for k, v in units.items()}
    old = pre["defender"]["turns"]
    stock = 4 if old else None
    for line in pre["tape"]:
        if line[1] == BOSS:
            stock = 4
        if line[2] == "legend":
            stock = line[5]
    seen = set()
    active = None
    lost = set()
    charges = Counter()
    fly = Counter()
    for n, owner, op, *args in r["tape"]:
        if owner == BOSS and active != n:
            active = n
            stock = 4
        if op == "dens-flight":
            mover, path, _goal = args
            limit = 80 if mover == BOSS else 30
            require(mover == owner and not path["cut"], "unresolved navigation")
            # A detached mantle can reappear over its previous host.
            if mover == BOSS:
                consistent(path["cells"][0] == cells[mover], "discontinuous dragon")
            cost, carry = grid.travel(m, path["cells"], 3 if mover == BOSS else 1)
            fly[n, mover] += cost
            consistent(
                cost == path["feet"]
                and carry == path["carry"]
                and fly[n, mover] <= path["budget"] == limit,
                "invalid flight",
            )
            cells[mover] = path["cells"][-1]
        elif op == "legend":
            require(
                (n, owner) not in seen and owner != BOSS and 0 <= args[2] == stock - 1,
                "stolen legendary action",
            )
            seen.add((n, owner))
            stock -= 1
        elif op == "hit":
            dest, _source, damage, before, after, temp, new_temp = args
            if dest in hp:
                require(
                    dest in room
                    and hp[dest] == before
                    and after == max(0, before - max(0, damage - temp))
                    and new_temp == max(0, temp - damage),
                    "unpaid damage or attack outside room",
                )
                hp[dest] = after
        elif op == "down":
            lost.add(args[0])
        elif op == "dropped":
            require(args[0] in lost, "false drop")
            lost.remove(args[0])
        elif op == "air" and args[-1] >= 6:
            hp[args[0]] = 0
        elif op == "death":
            require(
                hp[args[0]] == 0 and args[2] == int(args[1] == 20), "unearned revival"
            )
            hp[args[0]] = args[2]
        elif op == "left":
            for k in args[0]:
                require(k in room and hp[k] > 0, "invalid exit")
                room.remove(k)
        elif op == "breath":
            ray, targets, dice = args
            consistent(
                len(dice) == 12
                and len(targets) == len(set(targets))
                and all(
                    span(m, ray["start"], t) <= 60
                    and grid.segment(tuple(ray["start"]), tuple(t))
                    for t in ray["cells"]
                ),
                "impossible breath",
            )
            require(not charges[n], "extra breath")
            charges[n] += 3
        elif op == "attack" and owner == BOSS:
            charges[n] += 1
            require(charges[n] <= 3, "extra dragon attack")
        elif op == "resist":
            require(args[-1] == args[-3] // 2 + args[-2], "wrong physical resistance")
    require(not lost and all(hp[v[0]] == v[2] for v in r["party"]), "inconsistent hp")
    for v in r["party"]:
        if r["reason"] not in ("dark", "loose"):
            require(v[2] or v[3] or v[4], "death saves outstanding")


def payments(m, old, r, who):
    pre = old["after"]
    tx = {v[1]: v for v in r["ops"]}
    seen = set()
    require(len(tx) == len(r["ops"]), "duplicate action")
    inventory = {i: list(a) for i, *a in pre["end"]["gems"]}
    locations = {x[0]: x[1] for x in pre["end"]["people"]}
    slots = {x[0]: x[8][:] for x in pre["end"]["people"]}
    for u, k, verb, ch, t, end, dest, changes in r["ops"]:
        require(r["start"] <= t <= end <= r["at"], "travel clock")
        if ch in ("free", "main", "bonus"):
            require((u, t, ch) not in seen, "reused action")
            seen.add((u, t, ch))
        for x, src, tgt, before, after in changes:
            if x in (A, D):
                require(inventory[x] == [src, before], "missing cargo")
                inventory[x] = [tgt, after]
            if x in locations:
                require(locations[x] == src, "old body position")
                locations[x] = tgt
    for u, k, t, paid, before, after in r["debits"]:
        require(
            paid
            and u == B
            and tx[k][2] == "vigil-door"
            and slots[u] == before
            and tx[k][4] == t
            and tx[k][7] == [[B, "B13-hoard", "cove", None, None]],
            "unavailable pilot departure or stowaway",
        )
        differences = [x - y for x, y in zip(before, after, strict=True)]
        require(
            sum(differences) == sum(differences[3:]) == 1 and min(differences) == 0,
            "unpaid teleport",
        )
        slots[u] = after
    require(
        len(r["debits"]) == sum(x[2] == "vigil-door" for x in tx.values()),
        "missing debit",
    )
    for t, u, level in r["spells"]:
        slots[u][level - 1] -= 1
    for x in r["party"]:
        require(
            x[7] == slots[x[0]] and (x[0] not in (who, B) or locations[x[0]] == x[1]),
            "slot or position drift",
        )
    require(
        r["cargo"][:2] == [[key, *inventory[key]] for key in (A, D)],
        "dropped cargo changed hands",
    )
    for job in old["first"]["prior"]["visit"]["assignments"]:
        if job["state"] == "home":
            continue
        check = [v for v in r["returning"] if v["who"] == job["id"]]
        point = next(
            x["cells"][-1]
            for x in reversed(old["first"]["prior"]["visit"]["turns"])
            if x["id"] == job["id"]
        )
        for i, v in enumerate(check):
            cells = v["cells"]
            consistent(
                v["at"] == job["due"] + 6 * i <= r["start"]
                and cells[0] == point
                and grid.travel(m, cells, 1, False)[0] == v["feet"] <= 30,
                "pirate returned for free",
            )
            point = cells[-1]
        require(point == job["origin"], "guard disappeared")
    journeys = [e for e in r["ops"] if e[2] == "journey"]
    mounts = [e for e in r["ops"] if e[2] == "install"]
    if r["reason"] == "installed":
        first = pre["end"]["gems"][0][2]
        require(
            len(mounts) == 2
            and r["index"] == COVE
            and r["escapedAt"] is not None
            and all(
                r["escapedAt"] <= e[4] < old["first"]["prior"]["night"]
                and e[5] - e[4] == 8400
                for e in journeys
            ),
            "unproved exit",
        )
        for gem, holder in ((A, first), (D, who)):
            legs = [
                (e[2], step[1:])
                for e in tx.values()
                for step in e[-1]
                if step[0] == gem
            ]
            require(
                legs[-3:]
                == [
                    ("journey", ["cove", "square", holder, holder]),
                    ("move", ["square", "vane", holder, holder]),
                    ("install", ["vane", "vane", holder, None]),
                ],
                "no handoff or install",
            )
    else:
        require(not journeys and not mounts, "phantom completion")
    return tx


def check(m, key, q, row, previous_record):
    name, _seat, _companion, face, arm, seed = key
    if name == "return":
        return survey.home(m, key, row)
    if name == "split":
        return division(m, key, q, row)
    if name == "entry":
        return survey.check(m, key, q, row, previous_record)
    if name == "repair":
        return grid.check_eye(m, row["next"]["eye"])
    if name in ("news", "mirror"):
        return scout(m, key, q, row)
    old = row.get("previous", row)
    pre = old["after"]
    person = pre["grasp"]["rider"]
    cfg = q["world"]["situation"]["dens"]
    if face == "foot" and arm == "late":
        require(pre == previous_record[1], "cannot reproduce previous handoff")
    if "route" not in row:
        require(
            pre == previous_record[1] and pre["stage"] == "stranded", "lost a carrier"
        )
        return
    require(pre["stage"] == "foot-stop", "foreign start")
    r = row["route"]
    require(
        not r["rankEligible"]
        and r["start"] == pre["end"]["at"]
        and r["begin"] == pre["round"]
        and r["reason"] in ("dead", "stable", "dark", "installed", "loose"),
        "observation bound",
    )
    if r["reason"] == "loose":
        require(
            r["cargo"][1] == [D, ZONES[r["index"]], None]
            and any(x[0] == person and x[2] > 0 for x in r["party"])
            and any(e[2] == "perch-fall" for e in r["ops"]),
            "missing dropped item",
        )
    initiative(pre, r, seed, person)
    tx = payments(m, old, r, person)
    crossings(m, r, pre, person, seed, cfg, tx)
    fungi(m, r, person, seed, cfg)
    battle(m, r, pre, person)


def scout(m, key, q, row):
    _, _seat, passenger, _, _, seed = key
    arm = q["world"]["situation"]["news"]
    first = row.get("first", row)
    before = first["prior"]
    require(
        before["seed"] == seed
        and not before["faults"]
        and not before["rankEligible"]
        and before["initial"]["roster"] == ["Wizard", "Guard", "Bard", "Guide"]
        and "packet" not in q["world"]["situation"],
        "scout or payment changed",
    )
    if "next" not in before:
        require(
            before["stop"] != "returned" and first["after"] is None, "lost scouting"
        )
        return
    nxt = before["next"]
    eye = nxt["eye"]
    sensor = eye["sensor"]
    relay = nxt["relay"]
    require(
        not nxt.get("shared")
        and before["stop"] == "returned"
        and nxt["prepared"]
        and nxt["actions"][0][0] == G
        and nxt["actions"][0][2] == "describe-return-route"
        and nxt["actions"][0][5] - nxt["actions"][0][4] == 6,
        "unearned route",
    )
    actions = {x[1]: x for x in nxt["actions"]}
    require(
        not any(v[2] == "compare-directions" for v in actions.values()),
        "borrowed chart",
    )
    for who, tid, t, paid, b, a in nxt["charges"]:
        c = b[:]
        c[3] -= 1
        require(
            paid
            and c == a
            and actions[tid][0] == who
            and t == actions[tid][4]
            and actions[tid][2]
            == ("cast:Arcane Eye" if who == W else "cast:Dimension Door"),
            "unfunded trip",
        )
    require(
        nxt["charges"][0][0:2] == [W, sensor["id"]]
        and sensor["until"] - sensor["at"] == 3600,
        "unpaid eye",
    )
    if nxt["stage"] != "arrived":
        require(
            nxt["stage"] == "voice" and nxt["voice"]["heard"] and row["after"] is None,
            "unresolved trip",
        )
        return
    grid.check_eye(m, eye)
    require(
        len(nxt["charges"]) == 2
        and nxt["charges"][1][0] == B
        and relay["actor"] == W
        and relay["recipient"] == B
        and relay["feet"] == [-215, -380, 0]
        and relay["event"] == eye["picture"]["id"]
        and relay["source"] == sensor["id"]
        and actions[relay["action"]][2] == "explain-course"
        and actions[relay["action"]][5] - actions[relay["action"]][4] == 6
        and relay["received"] < nxt["end"]
        and sensor["status"] == ("visualized" if arm == "ended" else "watching"),
        "uncommunicated information",
    )
    for leg in eye["log"]:
        require(
            actions[leg["id"]][:5] == [W, leg["id"], "guide-eye", "bonus", leg["at"]],
            "free eye movement",
        )
    if first["after"] is None:
        require(before["last"]["stage"] == "shore-alert", "missed the alarm")
        return
    f = first["after"]
    previous.earlier.fight(m, q, first)
    previous.earlier.paid(f)
    if "first" not in row:
        require(f["stage"] in ("installed", "lair", "split"), "lost withdrawal")
        if f["stage"] == "installed":
            require(
                f["end"]["people"][0][7] is None
                and f["end"]["gems"] == [[A, "vane", None], [D, "vane", None]],
                "eye active after travelling",
            )
        return
    p = row["after"]
    ready = p["ready"]
    sample = ready["sight"]
    who = W if passenger == "wizard" else H
    role = "Wizard" if who == W else "Guard"
    active = p["shore"]["people"][0][7] == "Arcane Eye"
    require(
        active == (arm != "ended") == sample["available"]
        and p["end"]["people"][0][7] is None
        and sample["at"] == ready["at"]
        and sample["source"] == sensor["id"]
        and sample["picture"] == eye["picture"]["id"]
        and ready["at"] < sensor["until"]
        and p["departed"]["at"] == ready["at"] + 6,
        "unpaid or expired contact",
    )
    previous.previous.knowledge(m, ("field", False, "hand", "secure", seed), q, row)
    pos = previous.timing(
        m, ("field", "Wizard", passenger, "step", seed), f, p, role, who
    )
    hand = min(
        grid.squares(pos, 3),
        key=lambda t: (
            span(m, t, p["defender"]["truth"]),
            sum(v * v for v in grid.delta(t, p["defender"]["truth"])),
            t,
        ),
    )
    eyes = [160, 90, 0]
    west = [145, 110, 0]
    east = [155, 110, 0]
    dark = [u[6] for u in f["record"]["combat"]["final"] if u[1] and u[5] == "darkness"]
    seen = ready["destination"] == "B13-hoard" and all(
        span(m, eyes, t) <= 30
        and grid.segment(tuple(eyes), tuple(t))
        and all(span(m, marker, t) > 15 for marker in dark)
        for t in [eyes, hand, east, west]
    )
    expected = (
        "inactive"
        if not active
        else "no-view" if not seen else "shared" if arm == "share" else "withheld"
    )
    message = sample["message"]
    require(
        sample["reason"] == expected
        and message
        == (
            {
                "from": W,
                "recipient": B,
                "observed": ready["at"],
                "received": ready["at"],
                "source": ready["id"],
                "expires": sensor["until"],
                "hand": list(hand),
            }
            if expected == "shared"
            else None
        ),
        "unearned report",
    )
    shift = (
        q["world"]["situation"].get("arrival") == "west"
        and ready["destination"] == "B13-hoard"
    ) or bool(message and span(m, hand, east) > 5 and span(m, hand, west) <= 5)
    visit = (
        "side" if shift else "field",
        "Wizard",
        "guest" if who == W else "guard",
        "step",
        seed,
    )
    previous.consume(visit, m, q, f, p, who, role)
    previous.custody(f, p, who, role)
    previous.combat(m, visit, f, p, pos, who, role)


def division(m, key, q, r):
    _, seat, rider, _, policy, seed = key
    z = r.get("previous", r)
    if "first" not in z:
        previous.verify(m, ("field", seat, rider, "direct", seed), q, z)
        return
    v = z["after"]
    # The first transfer may finish a full turn before the last aid check.
    # Compare both actual receipts. Only the pilot's cooldown starts on
    # arrival. The guard, item and casualty still use the later checkpoint.
    trial = ("escape", seat, rider, "foot", seed)
    arrival = z["first"]["after"]["end"]
    if v["ready"] and v["ready"]["at"] == v["shore"]["at"] + 6:
        require(
            arrival["at"] + 6 == v["shore"]["at"]
            and arrival["people"][2] == v["shore"]["people"][2]
            and v["aid"][-1][0] == v["shore"]["at"]
            and v["aid"][-1][1:3] == [G, "save"]
            and v["events"][0]["at"] == arrival["at"] + 6
            and v["events"][0]["op"] == "healing"
            and all(e[0] != B or e[4] >= arrival["at"] + 6 for e in v["entries"]),
            "unearned pilot turn",
        )
        previous.previous.knowledge(m, ("escape", False, "hand", "secure", seed), q, z)
        # The legacy clock audit expects the last pilot turn as its anchor.
        previous.verify(m, trial, q, {**z, "after": {**v, "shore": arrival}})
    else:
        previous.verify(m, trial, q, z)
    decision = v["division"]
    require(
        bool(decision and decision["leave"]) == ("route" in r), "walk without agreement"
    )
    if decision:
        cues = decision["observed"]
        require(
            set(cues) == {"visible", "free", "standing"}
            and all(
                type(v) is bool
                for v in (cues.values() if cues["visible"] else [cues["visible"]])
            )
            and (cues["visible"] or cues["free"] is cues["standing"] is None)
            and decision["leave"]
            == (policy == "separate" or policy == "confirmed" and all(cues.values())),
            "hidden pilot",
        )
        reaction = next(
            e
            for e in v["events"]
            if e["op"] == "check" and e["passed"] and e.get("reaction")
        )
        require(
            decision["at"] == reaction["at"] + 6 * (decision["n"] - reaction["turn"])
            and decision["at"] >= reaction["at"],
            "premature choice",
        )
    if "route" in r:
        check(m, ("trail", seat, rider, "foot", "walk", seed), q, r, None)
