"""Read the H6 clock, last expedition, roster, and intervention costs independently."""

import gzip
import json
from collections import Counter, defaultdict
from functools import cache

from strength.adventure.grid_policy import MODES, choose, consistent

from acid_check import assess
from den_inputs import floor

POLICIES = {"den-ledge": "center", "den-view": "corners", "den-talk": "request"}
from west_care_check import people
from west_check import (
    checklight,
    digest,
    encode,
    home,
    packet,
    read,
    require,
    roll,
    source,
    stamp,
)
from west_run import inputs, supplies


@cache
def chapter():
    return floor()


def entrance(raw, before, continuation, door):
    key = before["key"]
    require(
        door["key"] == continuation["key"] == key
        and stamp(continuation) == door["prior"]
        and stamp(before) == door["path"]
        and [raw["index"], raw["seed"], raw["role"], raw["ruler"], raw["edition"]]
        == [key[0], *key[2:6]]
        and not door["eligible"],
        "wrong start",
    )
    c = Counter(starts=1)
    c[door["reason"]] += 1
    require(
        door["entry"] == continuation["reason"] and door["at"] == continuation["at"],
        "different return",
    )
    if door["entry"] not in ("already-up", "returned-upper"):
        require(
            door["reason"] == "earlier-stop" and "line" not in door, "false arrival"
        )
        return c
    ch = chapter()
    initial = before["battle"]
    trial = continuation.get("follow", initial)
    require(
        trial["key"] == "upper"
        and not trial["water"]
        and not trial["snake"]
        and trial["at"] == door["at"]
        and trial["final"] == door["before"]
        and door["west"] == stamp(trial)
        and door["postAlarm"] == before["alarm"]
        and door["westAlarm"] == trial["alarm"]
        and door["cargo"] == before["cargo"]
        and door["queue"] == trial["queue"]
        and door["spent"] == trial["spent"],
        "lost party state",
    )
    c["upper"] += 1
    c["alreadySigned"] += int(door["cargo"])
    if door["reason"] != "at-door":
        require(
            door["reason"] in ("light-ended", "time-observed", "light-unavailable")
            and "roster" not in door,
            "phantom invitation",
        )
        return c
    require(
        door["seed"] == roll(key[2], 1073741823, "1A-den", 1)
        and door["arrival"] == raw["arrival"],
        "different encounter",
    )
    at = door["at"] + 6
    tower = trial["lamp"]
    last = next((e for e in reversed(tower["events"]) if e[1] == "relit"), None)
    old = continuation.get("relit", before["light"])
    kind, holder, until = (
        (last[4] if last else old["method"]),
        tower["holder"],
        (last[6] if last else old["until"]),
    )
    if "replacement" in door:
        require(not holder or until <= at + 6 or tower["extinct"], "free new light")
        bill = door["replacement"]
        checklight(
            dict(
                light=bill,
                opening=door["before"],
                prep=door["fees"],
                stop="western-window",
            ),
            people(raw),
        )
        kind, holder, until = bill["method"], bill["id"], bill["until"]
        at += 18 if "help" in bill else 12 if kind in ("Lamp", "Hooded Lantern") else 6
        require(at == bill["from"], "early substitution")
        c["replacement"] += 1
    if kind == "Dancing Lights":
        require(
            door["movedLights"][:2] == [holder, at]
            and len(door["movedLights"][2]) == 4
            and next(w for w in door["line"] if w["id"] == holder)["con"] == kind,
            "unpaid lights",
        )
        at += 6
    require(
        door["now"] == at < until
        and at < 259200
        and door["source"]
        == dict(
            name=kind,
            keeper=holder,
            until=until,
            object=kind in ("Torch", "Lamp", "Hooded Lantern"),
        ),
        "expired light",
    )
    c[kind] += 1
    for old, standing in zip(door["before"], door["line"], strict=True):
        k = standing["id"]
        require(
            standing["hp"] > 0
            and not standing["dead"]
            and standing["point"] == ch["entry"][door["queue"].index(k)]
            and all(
                standing[z] == old[z]
                for z in old
                if z not in ("point", "armor", "armorUntil", "con")
            ),
            "restored from fresh card",
        )
        if standing["armor"] != old["armor"]:
            require(
                0 < old["armorUntil"] <= at + raw["arrival"]
                and not standing["armorUntil"],
                "unpaid armor",
            )
    roster = door["roster"]
    names = [f"den-goblin-{i}" for i in range(1, 6)]
    runners = [
        f for f in raw["foes"] if f[2] == "escaped" and f[3] <= raw["arrival"] + at
    ]
    require(
        len(runners) <= 1
        and [q["id"] for q in roster]
        == names + [f[0] for f in runners] + ["Errk", "Yeemik"],
        "unsupported roster",
    )
    if runners:
        r = runners[0]
        require(
            roster[5]["hp"] == r[1]
            and roster[5]["arrival"] == r[3]
            and roster[5]["point"] == ch["runner"],
            "new messenger",
        )
        c["runner"] += 1
        c["runnerHP"] += r[1]
    for i, z in enumerate(roster):
        boss = z["id"] in ("Errk", "Yeemik")
        bow = raw["edition"] == "XMM" or not boss
        require(
            z["label"] == ("Goblin Boss" if boss else "Goblin")
            and z["armor"] == (17 if boss else 15) - 2 * bow
            and z["bow"] == bow,
            "wrong arms",
        )
        if z["id"] in names:
            require(
                z["hp"] == (10 if key[5] == "XMM" else 7)
                and z["point"] == ch["lower"][i],
                "replaced guard",
            )
        if boss:
            require(
                z["hp"] == 21 and z["point"] == ch["bosses"][i - len(roster)],
                "boss changed",
            )
    require(
        door["captive"]
        == dict(id="Sildar", hp=1, max=27, point=ch["guideAt"], bound=True, ac=10),
        "freed or equipped too early",
    )
    require(
        len(set(tuple(m["point"]) for m in [*roster, *door["line"], door["captive"]]))
        == len(roster) + 5,
        "occupied square",
    )
    return c


def span(p, q, rule, phase=0):
    a, b, _ = sorted((abs(i - j) for i, j in zip(p, q, strict=True)), reverse=True)
    return 5 * (a + int(rule == "alternating") * ((b + phase % 2) // 2))


def sight(p, q, area):
    if p == q:
        return True
    n = 8 * max(abs(p[0] - q[0]), abs(p[1] - q[1]))
    for i in range(n + 1):
        x, y, z = [a * (n - i) + b * i for a, b in zip(p, q, strict=True)]
        cell = ((2 * x + n) // (2 * n), (2 * y + n) // (2 * n))
        if cell not in area or area[cell] * n > z + n:
            return False
    return True


def stage(raw, door, item, mode):
    chief = mode == "chief"
    pool = mode == "pools" or chief
    zone = "H8" if chief else "H7" if pool else "H6"
    # Inputs must be identical even when a printed condition changes.
    stripped = {k: v for k, v in item.items() if k != "fight"}
    require(
        stripped == door and ("fight" in item) == (pool or door["reason"] == "at-door"),
        "unmatched appointment",
    )
    c = Counter(starts=1)
    if "fight" not in item:
        return c
    b = item["fight"]
    require(("corners" if pool else POLICIES[mode]) == b["rule"], "mixed policies")
    seed = door["seed"]
    grid = raw["ruler"]
    mod = raw["edition"] == "XMM"
    require(
        b["from"] == stamp(door) and b["seed"] == seed and b["at"] >= door["now"],
        "borrowed encounter",
    )
    guards = {g["id"]: g for g in door["roster"]}
    players = {f["id"]: f for f in door["line"]}
    sheet = people(raw)
    pts = {k: v["point"] for k, v in (players | guards).items()}
    if not pool:
        pts["Sildar"] = door["captive"]["point"]
    from den_rays import area as map_area

    positions = map_area(zone)
    departed = set()
    held = None
    retries = 0
    restrained = False
    ambushed = {
        k
        for k in players
        if chief and door["foreseen"] and sheet[k]["profile"]["skills"][5] < 4
    }
    ammunition = {g: v["budget"] for g, v in guards.items()}
    if chief:
        c["surprised"] = len(ambushed)
    ground = None
    source_id = door["source"]["keeper"]
    relay_time = None
    messenger = None
    herald = door.get("emissary", "courier")
    arrival = None
    trigger = None
    health = {k: v["hp"] for k, v in (players | guards).items()}
    laying = {k: v["lay"] for k, v in players.items()}
    ammo = {k: v["ammo"] for k, v in players.items()}
    items = {k: dict(v["gear"]) for k, v in players.items()}
    slots = {k: v["slots"][:] for k, v in players.items()}
    cash = Counter()
    for t, k, v, name, via, rank, before, after, grant, channel in b["resources"]:
        src, sid, label = json.loads(grant)
        require(
            k == src
            and sid == sheet[k]["sourceId"]
            and label in sheet[k]["rules"]
            and json.loads(label)[-1] == name
            and via in sheet[k]["rules"][label]["families"]
            and before == slots[k],
            "wrong source",
        )
        if via == "slot":
            require(
                rank == 1 and before[0] > 0 and after == [before[0] - 1] + before[1:],
                "missing slot",
            )
            c["spent"] += 1
        else:
            require(via == "cantrip" and not rank and before == after, "free casting")
        slots[k] = after[:]
        cash[t - raw["arrival"], k, v, name] += 1
    c["entered"] += 1
    c[b["reason"]] += 1
    d = {}
    for rd, k, tag, v, i, n, observed in b["draws"]:
        key = (rd, k, tag, v, i)
        require(key not in d and roll(seed, n, zone, *key) == observed, "changed throw")
        d[key] = observed
    for stream, serial, old, after, original, value, *e in b["tape"]:
        require(
            e[0] == ("chief" if chief else "pools" if pool else "den")
            and e[1] > 0
            and value == roll(seed, e[-2], "one-a", *e),
            "unfunded damage event",
        )
    for choice in b["ties"]:
        face = roll(seed, len(choice["candidates"]), "target-tie", *choice["address"])
        require(
            choice["address"][0] == zone
            and face == choice["die"]
            and choice["target"] == choice["candidates"][face - 1],
            "invalid peer selection",
        )
    order = {k: i for i, (k, *_) in enumerate(b["init"])}
    expected = []
    for i, k in enumerate(players):
        base = d[0, k, "initiative", "", 0]
        require(
            ((0, k, "initiative-surprised", "", 0) in d) == (k in ambushed),
            "false surprise",
        )
        if k in ambushed:
            base = min(base, d[0, k, "initiative-surprised", "", 0])
        expected.append([k, base + sheet[k]["profile"]["stat"][1], i])
    for i, (k, g) in enumerate(guards.items()):
        role = "leaders" if g["label"] == "Goblin Boss" else "lower"
        if pool:
            role = g["band"]
        base = d[0, role, "initiative", "", 0]
        require(
            ((0, role, "initiative-hidden", "", 0) in d) == (len(ambushed) == 4),
            "unearned advantage",
        )
        if len(ambushed) == 4:
            base = max(base, d[0, role, "initiative-hidden", "", 0])
        expected.append([k, base + 2, 10 + i])
    require(
        sorted(expected, key=lambda x: (-x[1], x[2])) == b["init"],
        "initiative mismatch",
    )
    prev = (0, 0)
    fallen = set()
    screens = {}
    chilled = {}
    close = False
    warning = None
    reporter = None
    petition = None
    answered = False
    cloud = {}
    outcomes = {}
    prone = set()
    reply = None
    limit = 0
    unconscious = set()

    def visible(p, q):
        if mode != "den-ledge":
            from den_rays import paths

            return bool(paths(tuple(p), tuple(q), zone))
        return sight(p, q, positions)

    shielded = {}
    for idx, (rd, time, k, t, *a) in enumerate(b["events"]):
        require(
            prev <= (rd, order[k])
            and time == door["now"] + 6 * (rd - 1) + 6 * order[k] // len(order)
            and time <= b["at"],
            "turn clock",
        )
        if prev != (rd, order[k]):
            phase = 0
            # A caster's turn still starts when it emits no logged action.
            chilled = {
                name: expiry
                for name, expiry in chilled.items()
                if (rd, order[k]) < expiry
            }
            limit = (
                ((40 if guards[k]["label"] == "Wolf" else 30) - 10 * int(k in chilled))
                if k in guards
                else sheet[k]["profile"]["speed"]
            )
            shielded.pop(k, None)
        prev = rd, order[k]
        if t == "placed":
            require(k in players or k in guards, "unknown hand")
            require(
                door["source"]["object"]
                and ground is None
                and a[0] == source_id
                and a[1] == pts[source_id],
                "incorrect lamp",
            )
            ground = a[1]
        elif t == "picked":
            require(
                pool
                and ground is not None
                and a[:3] == [source_id, k, ground]
                and a[3] == pts[k]
                and span(pts[k], ground, grid) <= 5,
                "light out of reach",
            )
            ground = None
            source_id = k
            c["recoveredLight"] += 1
        elif t == "run":
            who, path, paid, remaining, witnesses = a
            require(
                pool
                and k in ("bridge", herald)
                and who == ("watch" if k == "bridge" else "courier")
                and (k == "bridge" or trigger is not None)
                and k not in departed
                and health[k] > 0
                and remaining == limit,
                "lost messenger",
            )
            consistent(
                path[0] == pts[k]
                and path[-1]
                not in [
                    point
                    for name, point in pts.items()
                    if name != k and health[name] > 0 and name not in departed
                ],
                "run overlap",
            )
            travel = 0
            steps = 0
            for start, end in zip(path, path[1:]):
                consistent(
                    span(start, end, "square") == 5
                    and positions.get(tuple(end[:2])) == end[2],
                    "unpaid retreat",
                )
                travel += span(start, end, grid, steps)
                steps += int(sum(x != y for x, y in zip(start, end, strict=True)) > 1)
            consistent(travel == paid <= limit, "run budget")
            pts[k] = path[-1]
            limit -= travel
        elif t == "alert-pools":
            require(
                pool
                and k == "bridge"
                and relay_time is None
                and health[k] > 0
                and a[:1] == [k]
                and a[2] == pts[k] == [19, 7, 0]
                and a[3] == time,
                "teleported report",
            )
            relay_time = time
            c["fromBridge"] += 1
        elif t == "pools-contact":
            require(
                pool and not trigger and a[0] in guards and a[0] != "bridge",
                "invented combat",
            )
            require(
                not door.get("awaitClash") or a[1] in ("attack", "hostile"),
                "early signal",
            )
            trigger = time
        elif t == "on-stairs":
            require(
                pool
                and k == herald
                and not departed
                and trigger is not None
                and time >= trigger
                and pts[k] == a[1] == [22, 9, 0]
                and a[2]["hp"] == health[k] > 0
                and a[2]["by"] == k
                and a[2]["depart"] == time
                and a[2]["due"] == time + 6,
                "teleported warning",
            )
            departed.add(k)
            messenger = a[2]
            c["sent"] += 1
        elif t == "alert-chief":
            require(
                messenger
                and time >= messenger["due"] == a[1]
                and a[0] == herald
                and not arrival,
                "early warning",
            )
            arrival = a[1]
            c["told"] += 1
        elif t == "bite":
            pc, pack, face, extra, save, prone_now = a
            require(
                guards[k]["label"] == "Wolf"
                and (
                    face is None
                    if mod or not health[pc]
                    else face == d[rd, k, "keep-feet", pc, 0]
                )
                and prone_now == (face is None or face + extra + save < 11),
                "bad trip",
            )
            if prone_now:
                prone.add(pc)
                c["trip"] += 1
        elif t == "spring":
            require(
                chief
                and k in guards
                and a[0] == k
                and a[1] in players
                and door["foreseen"]
                and a[2] == (a[1] in ambushed),
                "invented ambush",
            )
            c["concealed"] += int(a[2])
        elif t == "grapple":
            target, dc = a
            prior = b["events"][idx - 1]
            if prior[3] == "release" and prior[-1] == "switch":
                prior = b["events"][idx - 2]
            require(
                prior[:3] == [rd, time, k]
                and chief
                and mod
                and k == "Klarg"
                and held is None
                and dc == 12
                and prior[3] == "foe-attack"
                and prior[5:7] == [target, "Grab"]
                and prior[14],
                "invalid grapple",
            )
            held = target
            c["grabs"] += 1
        elif t == "struggle":
            prof = sheet[k]["profile"]
            require(
                "Acrobatics" not in prof["trained"]
                and k == held
                and k in prone
                and a[0] == d[rd, k, "escape-grab", "", 0]
                and a[1] == max(prof["skills"][0], prof["stat"][1])
                and a[2] == (a[0] + a[1] >= 12),
                "impossible struggle",
            )
            c["struggles"] += 1
            c["freed"] += int(a[2])
        elif t == "release":
            require(
                held == a[0]
                and held is not None
                and (
                    a[1] == "escape"
                    and b["events"][idx - 1][3] == "struggle"
                    and b["events"][idx - 1][-1]
                    or a[1] == "defeated"
                    and not health["Klarg"]
                    or a[1] in ("move", "withdraw", "switch")
                    and k == "Klarg"
                ),
                "unpaid release",
            )
            held = None
        elif t == "break-away":
            require(
                chief
                and k == "Klarg"
                and not restrained
                and not held
                and all(health[g] == 0 for g in guards if g != k),
                "early departure",
            )
            require(a[2] == limit, "stair budget")
            c["departure"] += 1
        elif t == "squeeze":
            require(
                k == a[0] == "Klarg"
                and all(health[g] == 0 for g in guards if g != k)
                and pts[k] == [19, 11, 0]
                and a[1] == d[rd, k, "chimney", "", 0]
                and a[2] == 2
                and a[3] == restrained
                and a[4] == (a[1] + 2 >= 10),
                "incorrect withdrawal",
            )
            retries += 1
            restrained = not a[4]
            if not restrained:
                departed.add(k)
            c["checks"] += 1
        elif t == "stand":
            require(k != held, "grappled rise")
            limit -= (sheet[k]["profile"]["speed"] + 1) // 2
            prone.discard(k)
            require(a[0] == limit, "free rise")
        if t in ("walk", "break-away"):
            require(k != held, "grappled movement")
            if t == "walk":
                path, paid, order_phase, left, dash = a
            else:
                path, paid, budget = a
                dash = False
                left = budget - paid
                order_phase = sum(
                    sum(p != q for p, q in zip(x, y, strict=True)) > 1
                    for x, y in zip(path, path[1:])
                )
            consistent(
                path[0] == pts[k]
                and path[-1]
                not in [
                    v
                    for key, v in pts.items()
                    if key != k and key not in departed and health.get(key, 1) > 0
                ],
                "overlap",
            )
            total = 0
            for i, j in zip(path, path[1:]):
                offsets = [abs(p - q) for p, q in zip(i, j, strict=True)]
                consistent(
                    positions.get(tuple(j[:2])) == j[2]
                    and max(offsets) == 1
                    and (i[2] == j[2] or i[0] == j[0] == 3)
                    and (not chief or j != [23, 13, 0]),
                    "crossed cliff",
                )
                total += span(i, j, grid, phase)
                phase += int(sum(offsets) > 1)
            if dash:
                limit += sheet[k]["profile"]["speed"]
            limit -= paid
            consistent(
                paid == total and order_phase == phase and left == limit >= 0,
                "movement ledger",
            )
            pts[k] = path[-1]
        elif t == "cover":
            from den_rays import cover

            kind, target, start, end, rays, bonus, peopleHere = a
            figures = [
                q
                for q, h in health.items()
                if h > 0 and q not in prone and q not in departed
            ] + ([] if pool else ["Sildar"])
            consistent(
                mode != "den-ledge"
                and start == pts[k]
                and end == pts[target]
                and set(figures) == set(peopleHere)
                and len(figures) == len(peopleHere),
                "phantom cover",
            )
            blocked = cover(start, end, {tuple(pts[f]) for f in figures}, zone)
            supplies = (
                chief
                and end[0] >= 24
                and end[1] >= 13
                and (start[0] < 24 or start[1] < 13)
            )
            consistent(
                rays == blocked
                and bonus == (5 if rays >= 3 else 2 if rays or supplies else 0),
                "rays mismatch",
            )
            screens[rd, k, kind, target] = bonus
            c["cover" + str(bonus)] += 1
        elif t == "slowed":
            target, by = a
            require(k in players and by == k and target in guards, "invalid slowdown")
            chilled[target] = (rd + 1, order[k])
        elif t == "redirect":
            one, two, p1, p2 = a
            consistent(
                span(pts[one], pts[two], grid) <= 5
                and p1 == pts[two]
                and p2 == pts[one],
                "illegal redirection",
            )
            pts[one], pts[two] = p1, p2
        elif t == "foe-attack":
            (
                part,
                pc,
                name,
                reach,
                adv,
                rollset,
                bonus,
                ac,
                first,
                shield,
                hit,
                n,
                harm,
                hp,
                tmp,
                out,
                left,
                dead,
            ) = a
            require(
                health[pc] == hp and hp > 0 and k in guards and health[k] > 0,
                "missing opponent",
            )
            consistent(
                reach == span(pts[k], pts[pc], grid) and visible(pts[k], pts[pc]),
                "bad line",
            )
            bear = chief and k == "Klarg"
            if bear:
                require(
                    (
                        mod
                        and (
                            name == "Grab"
                            and reach <= 10
                            or name == "Light Hammer"
                            and reach <= 60
                            and ammunition[k] > 0
                        )
                    )
                    or (
                        not mod
                        and (
                            name == "Morningstar"
                            and reach <= 5
                            or name == "Javelin"
                            and 5 <= reach <= 120
                        )
                    ),
                    "wrong chief weapon",
                )
                if name == "Light Hammer" and held == pc:
                    c["hammerHeld"] += 1
            else:
                require(
                    (name == "Bite" and guards[k]["label"] == "Wolf" and reach <= 5)
                    or (
                        name == "Scimitar"
                        and reach <= 5
                        and guards[k]["label"].startswith("Goblin")
                    )
                    or (name == "Shortbow" and guards[k]["bow"] and 5 <= reach <= 320)
                    or (name == "Javelin" and not guards[k]["bow"] and reach <= 120),
                    "wrong weapon",
                )
            if name in ("Shortbow", "Javelin") or name == "Light Hammer" and reach > 10:
                if ammunition[k] is not None:
                    ammunition[k] -= 1
                    require(ammunition[k] >= 0, "overdraft")
            require(
                not part
                or guards[k]["label"] == "Goblin Boss"
                and (mod or name == "Scimitar"),
                "extra attack",
            )
            tag = "guard-" + str(part)
            require(
                rollset == [d[rd, k, tag, pc, j] for j in range(1 + abs(adv))]
                and bonus == (2 if name == "Javelin" and not bear else 4),
                "incorrect to hit",
            )
            defense = screens.pop((rd, k, tag, pc), 0)
            require(ac == players[pc]["armor"] + defense, "incorrect armor")
            high = max(rollset) if adv > 0 else min(rollset)
            prior = shielded.get(pc, (0, 0)) > prev
            require(
                first
                == (high == 20 or high != 1 and high + bonus >= ac + 5 * int(prior))
                and hit
                == (high == 20 or high != 1 and high + bonus >= ac + 5 * int(shield)),
                "misread hit",
            )
            require(not prior or shield, "early expiry")
            if shield and not prior:
                require(first and high != 20, "unavailable response")
                cash[time, pc, pc, "Shield"] -= 1
                shielded[pc] = (rd + int(order[pc] < order[k]), order[pc])
            if hit:
                amount = (
                    bonus
                    - 2
                    + sum(
                        d[rd, k, tag + "-weapon", pc, j]
                        for j in range(
                            (1 + int(high == 20))
                            * (2 if name == "Bite" and not mod else 1)
                        )
                    )
                )
                if bear:
                    crit = 1 + int(high == 20)
                    size, faces = {
                        "Grab": (2, 6),
                        "Light Hammer": (3, 4),
                        "Morningstar": (2, 8),
                        "Javelin": (1, 6),
                    }[name]
                    amount = 2 + sum(
                        d[rd, k, tag + "-weapon", pc, s] for s in range(size * crit)
                    )
                    require(
                        all(
                            1 <= d[rd, k, tag + "-weapon", pc, s] <= faces
                            for s in range(size * crit)
                        ),
                        "incorrect weapon die",
                    )
                    if not mod and pc in ambushed and rd == 1:
                        amount += sum(
                            d[rd, k, tag + "-ambush", pc, s] for s in range(2 * crit)
                        )
                        c["ambushDamage"] += 1
                elif mod and adv > 0 and name != "Bite":
                    amount += sum(
                        d[rd, k, tag + "-extra", pc, j]
                        for j in range(1 + int(high == 20))
                    )
                require(n == amount, "incorrect damage")
            else:
                require(n == 0, "miss caused harm")
            require(
                (harm == n or harm == n // 2 and players[pc]["job"] == "Barbarian")
                and out == max(0, hp - max(0, harm - tmp))
                and left == max(0, tmp - harm),
                "unbalanced injury",
            )
            health[pc] = out
            if not out:
                prone.add(pc)
                unconscious.add(pc)
                c["falls"] += 1
            if dead:
                fallen.add(pc)
        elif t == "fire":
            ammo[k] -= 1
            require(ammo[k] == a[1] >= 0 and items[k].get(a[0]), "unpaid arrow")
        elif t == "throw":
            weapon, n, left = a
            require(
                items[k].get(weapon) == n == left + 1 and left >= 0, "unpaid weapon"
            )
            items[k][weapon] = left
        elif t == "cast":
            name, target, before, after = a
            cash[time, k, target, name] -= 1
        elif t == "hit":
            (
                aimed,
                target,
                weapon,
                role,
                rollset,
                bonus,
                plus,
                ac,
                hit,
                harm,
                *extra_edge,
            ) = a
            require(
                bool(extra_edge) == chief
                and (
                    not chief
                    or len(rollset) == 1 + abs(extra_edge[0])
                    and (extra_edge[0] <= 0 or restrained and target == "Klarg")
                ),
                "unjustified edge",
            )
            defense = screens.pop((rd, k, role, target), 0)
            require(
                ac == guards[target]["armor"] + defense
                and rollset == [d[rd, k, role, target, j] for j in range(len(rollset))],
                "unseen attack",
            )
            high = max(rollset) if extra_edge == [1] else min(rollset)
            require(
                hit == (high == 20 or high != 1 and high + bonus + plus >= ac)
                and (hit or not harm),
                "bad attack",
            )
        elif t == "enemy-hp":
            g, pre, harm, left, method = a
            require(pre == health[g] and left == max(0, pre - harm), "bad enemy injury")
            health[g] = left
        elif t == "death":
            value, extra, hp, fail, success, dead, stable = a
            require(
                not health[k]
                and k not in fallen
                and d[rd, k, "death", "", 0] == value
                and hp == int(value == 20),
                "unpaid recovery",
            )
            if dead:
                fallen.add(k)
            health[k] = hp
        elif t == "heal":
            name, how, n, hp, reach, lay = a
            consistent(
                span(pts[k], pts[name], grid) == reach
                and reach <= (60 if how == "Healing Word" else 5),
                "remote aid",
            )
            require(
                health[name] == 0
                and name not in fallen
                and hp == min(players[name]["max"], n),
                "wrong patient",
            )
            if how == "Lay on Hands":
                require(laying[k] == n + lay and lay >= 0, "wrong pool")
                laying[k] = lay
            else:
                require(
                    any(
                        r == rd
                        and j == k
                        and code == "cast"
                        and rest[:2] == [how, name]
                        for r, _, j, code, *rest in b["events"][:idx]
                    ),
                    "unpaid spell",
                )
            health[name] = hp
            c["revivals"] += 1
        elif t == "wind":
            require(
                health[k] == a[0]
                and a[1] == min(players[k]["max"], a[0] + 1 + d[rd, k, "wind", "", 0]),
                "bad wind",
            )
            health[k] = a[1]
        elif t == "area":
            area, common = a
            victims = assess(area, 1, k, grid)
            require(
                area["origin"] == pts[k]
                and (rd, k) not in cloud
                and common == d[rd, k, "spell-damage", "pool", 0],
                "bad area",
            )
            require(
                all(
                    pts[key] == square
                    for key, square in area["enemies"] + area["avoid"]
                )
                and set(q for q, _ in area["avoid"])
                == set(players) | (set() if pool else {"Sildar"}),
                "bad protected actors",
            )
            expected = {
                f
                for f in guards
                if f not in departed and health[f] > 0 and pts[f] in area["footprint"]
            }
            require(
                set(victims) <= expected
                and any(
                    evt[:6] == [rd, time, k, "cast", "Acid Splash", victims[0]]
                    for evt in b["events"][:idx]
                ),
                "unpaid splash",
            )
            for target in expected:
                outcomes[rd, k, target] = common
            cloud[rd, k] = common
            c["bursts"] += 1
            c["newTarget"] += int(area["initial"] not in victims)
            c["acidAffected"] += len(expected)
        elif t == "spell-save":
            target, name, die, modif, dc, passed, harm = a
            natural = d[rd, k, "save", target, 0]
            if restrained and target == "Klarg" and name != "Vicious Mockery":
                natural = min(natural, d[rd, k, "save", target, 1])
            require(
                die == natural and passed == (die + modif >= dc), "bad save outcome"
            )
            if name == "Acid Splash":
                require(
                    outcomes.pop((rd, k, target), None) == harm and modif == 2,
                    "wrong damage pool",
                )
        elif t == "called":
            require(
                mode == "den-talk"
                and not reporter
                and k in players
                and health[k] > 0
                and rd <= 2
                and visible(pts[k], pts["Sildar"])
                and b["firstSight"]
                and b["firstSight"]["time"] <= time,
                "unsupported call",
            )
            reporter = k
        elif t == "petition":
            f, h, skill, answer, team = a
            require(
                mode == "den-talk"
                and reporter
                and not petition
                and rd <= 2
                and all(q in players and health[q] > 0 for q in team)
                and k in team,
                "invalid attempt",
            )
            require(
                [f, h] == [d[rd, k, "petition", "den", n] for n in range(2)]
                and skill
                == sheet[k]["profile"]["skills"][8]
                == max(sheet[q]["profile"]["skills"][8] for q in team)
                and answer == (min(f, h) + skill >= 15),
                "wrong persuasion",
            )
            petition = b["offer"]
            require(
                petition["by"] == k
                and petition["at"] == time
                and petition["passed"] == answer
                and petition["aware"] == reporter
                and not any(
                    e[:3] == [rd, time, k]
                    and (
                        e[3] in ("hit", "aid", "fire", "throw", "dodge")
                        or (e[3] == "cast" and e[4] != "Healing Word")
                    )
                    for e in b["events"]
                ),
                "extra action",
            )
            c["asked"] += 1
            c["persuaded"] += int(answer)
        elif t == "hear-out":
            require(
                petition
                and petition["passed"]
                and not answered
                and k == "Yeemik"
                and health[k] > 0
                and petition["responded"] == time
                and any(health[f] > 0 for f in players)
                and time >= petition["at"]
                and not warning,
                "unconfirmed reply",
            )
            answered = True
        elif t == "drag":
            origin, end, victim, where, paid, saw, now = a
            consistent(
                k == "Yeemik"
                and origin == pts[k]
                and victim == pts["Sildar"]
                and origin == where
                and span(victim, origin, grid) == span(origin, end, grid) == 5
                and paid == 10
                and paid <= limit
                and where[1:] == [8, 2]
                and end
                not in [
                    v
                    for name, v in pts.items()
                    if name != k and health.get(name, 1) > 0
                ],
                "invalid hostage drag",
            )
            pts[k] = end
            pts["Sildar"] = where
            c["dragged"] += 1
            c["seeing"] += bool(now)
            c["revealed"] += int(not saw and bool(now))
            close = True
        elif t == "threat":
            require(
                k == "Yeemik" and health[k] > 0 and close and not warning,
                "unknown threat",
            )
            warning = b["signal"]
            require(
                warning["at"] == time
                and len(set(warning["observed"])) >= 2
                and all(
                    q in guards and not health[q] and guards[q]["label"] == "Goblin"
                    for q in warning["observed"]
                ),
                "imagined defeat",
            )
        elif t == "agree":
            require(
                k in players
                and health[k] > 0
                and warning
                and not reply
                and warning["response"] == k
                and warning["answered"] == time,
                "impossible answer",
            )
            reply = k
    require(
        not screens
        and not outcomes
        and (b["reason"] == "hearing") == answered
        and bool(petition) == bool(b["offer"])
        and not any(cash.values())
        and (b["reason"] == "parley") == bool(reply),
        "unpaid or unpaired",
    )
    if chief:
        require(
            b["exit"]
            == dict(attempts=retries, bound=restrained, escaped="Klarg" in departed)
            and b["held"] == held
            and b["prisoner"] is None
            and not warning
            and ground == b["lastLight"]
            and b["keeper"] == source_id
            and all(ammunition[g] == n for g, _, _, n, _ in b["ranks"]),
            "unverified chamber",
        )
        require(
            b["reason"] != "cleared"
            or all(not health[g] or g in departed for g in guards),
            "enemy standing",
        )
        c["expiredChief"] = int(not health["Klarg"])
        c["fled"] = int("Klarg" in departed)
        c["proofPossible"] = int(
            not health["Klarg"]
            and b["reason"] == "cleared"
            and any(health[w] for w in players)
        )
        c["mobileGroup"] = int(c["proofPossible"] and all(health[w] for w in players))
        c["originalAlive"] = int(c["proofPossible"] and not fallen)
    elif pool:
        route = b["relay"]
        require(
            b["prisoner"] is None
            and relay_time == route["bridge"]
            and arrival == route["reported"]
            and messenger == route["run"]
            and source_id == b["keeper"]
            and ground == b["lastLight"]
            and (trigger is not None) == route["opposition"],
            "incorrect relay",
        )
        require(
            (
                b["reason"] != "cleared"
                or not any(health[n] for n in guards if n not in departed)
            )
            and not warning,
            "uncleared",
        )
        c["allReady"] = int(
            b["reason"] == "cleared" and all(health[k] > 0 for k in players)
        )
        c["allAlive"] = int(b["reason"] == "cleared" and not fallen)
    else:
        require(
            b["prisoner"]["bound"]
            and b["prisoner"]["hp"] == 1
            and b["prisoner"]["pos"] == pts["Sildar"],
            "wrong custody",
        )
    for v in b["final"]:
        k = v["id"]
        require(
            (
                v["hp"],
                v["point"],
                v["dead"],
                v["slots"],
                v["ammo"],
                dict(v["gear"]),
                v["lay"],
            )
            == (health[k], pts[k], k in fallen, slots[k], ammo[k], items[k], laying[k]),
            "broken final resources",
        )
    require(
        all(health[k] == hp and q == pts[k] for k, hp, q, _, _ in b["ranks"]),
        "changed defender",
    )
    if not reply and b["reason"] == "no-active":
        require(
            all(not a["hp"] and (a["dead"] or a["stable"]) for a in b["final"]),
            "dead or unstable",
        )
    c["everSaw"] += int(bool(b["firstSight"]))
    c["dead"] += len(fallen)
    c["whole-dead"] += len(fallen) == 4
    c["injuredParty"] += bool(unconscious)
    c["cease"] = int(bool(reply) or answered)
    c["injuredAtCease"] = int(c["cease"] and any(health[f] == 0 for f in players))
    c["aloneAtCease"] = int(c["cease"] and sum(health[f] > 0 for f in players) == 1)
    c["noPriorSight"] += int(bool(reply) and not b["firstSight"])
    c["downAtReply"] += int(bool(reply) and any(not health[k] for k in players))
    return c


def collect():
    styles = list(POLICIES)
    counts = defaultdict(Counter)
    both = defaultdict(Counter)
    shifts = defaultdict(Counter)
    traces = {}
    conflict = {}
    parent = read(home / "shelter-pooled.json")
    require(
        not parent["eligible"]
        and parent["primary"] == "square"
        and not parent["quarantined"],
        "invalid shelter",
    )
    base = inputs() | {"den": chapter()}
    for side, origin in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        logs = defaultdict(list)

        def fetch(k, j, side=side, logs=logs):
            rows = packet(home, k, side, j)
            require(len(rows) == 8, "incomplete record")
            logs[k].append([j, digest(rows)])
            return rows

        for j in range(572):
            raw = json.loads(
                gzip.decompress((origin / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            west = fetch("torches-rested", j)
            second = fetch("shared-rested", j)
            doors = fetch("den-ready", j)
            stages = {k: fetch(k, j) for k in styles}
            byOrder = {z: {} for z in MODES}
            for i, x in enumerate(raw):
                byOrder[x["ruler"]][x["role"], x["edition"]] = i

            def inspect(
                ruler,
                key,
                i,
                side=side,
                stages=stages,
                raw=raw,
                doors=doors,
                j=j,
                west=west,
                second=second,
            ):
                x = raw[i]
                ed = x["edition"]
                owner = x["role"]
                prefix = (side, ed, ruler, owner)
                try:
                    c = entrance(x, west[i], second[i], doors[i])
                    for wave in (j // 286 + 1, "all"):
                        counts[prefix + ("door", wave)].update(c)
                    previous = None
                    for name in styles:
                        y = stages[name][i]
                        c = stage(x, doors[i], y, name)
                        for wave in (j // 286 + 1, "all"):
                            counts[prefix + (name, wave)].update(c)
                        if previous:
                            q = shifts[prefix + (name,)]
                            q[
                                str(int(previous["cease"] > 0))
                                + str(int(c["cease"] > 0))
                            ] += 1
                            q["newSight"] += int(
                                not previous["everSaw"] and c["everSaw"]
                            )
                            q["lostSight"] += int(
                                previous["everSaw"] and not c["everSaw"]
                            )
                            q["deaths"] += c["dead"] - previous["dead"]
                        previous = c
                except Exception:
                    print(side, j, i, locals().get("name"), flush=True)
                    raise

            verdict = choose(byOrder, inspect)
            if verdict["quarantined"]:
                conflict[f"{side}-{j}"] = verdict["quarantined"]
            for ruler, table in byOrder.items():
                require(len(table) == 4, "missing role")
                for ed in ("MM", "XMM"):
                    for name in styles:
                        pair = [
                            stages[name][table[k, ed]].get("fight", {}).get("reason")
                            for k in ("Cleric", "Ref")
                        ]
                        both[side, ed, ruler, name][
                            "".join(str(int(v in ("parley", "hearing"))) for v in pair)
                        ] += 1
        for name, records in logs.items():
            meta = read(home / name / side / "ready.json")
            uid = side + "-" + name
            require(
                not meta["eligible"]
                and meta["proof"] == digest(records)
                and meta["first"] == 0
                and meta["last"] == 572
                and meta["source"] == (origin / "level-one/address").read_text()
                and meta["variant"] == side
                and meta["pause"] == "actual",
                "unreliable batch",
            )
            if name.startswith("den-"):
                require(
                    meta.get("chamber") == POLICIES.get(name)
                    and meta["equipment"] == supplies()
                    and meta["policy"] == "restore"
                    and meta["predecessor"] == digest(parent)
                    and meta["printed"] == digest(base)
                    and meta["treatment"] == "individual",
                    "mismatched trial",
                )
            else:
                require(meta["proof"] == parent["observed"][uid], "new history")
            traces[uid] = meta["proof"]
    output = dict(
        eligible=False,
        earlier=digest(parent),
        sources=digest(base),
        observed=traces,
        summary=[[*k, q] for k, q in counts.items()],
        pairs=[[*k, q] for k, q in both.items()],
        changed=[[*k, q] for k, q in shifts.items()],
        primary="alternating" if conflict else "square",
        quarantined=conflict,
    )
    for k, q in counts.items():
        if k[1:3] == ("XMM", "square") and k[5] == "all":
            print(k, dict(q))
    print(digest(output))
    (home / "den-ledger.json").write_bytes(encode(output))


if __name__ == "__main__":
    collect()
