"""Read the H6 clock, last expedition, roster, and intervention costs independently."""

import gzip
import json
from collections import Counter, defaultdict
from functools import cache

from acid_check import assess
from den_inputs import floor

from strength.adventure.grid_policy import MODES, choose, consistent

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
    # Inputs must be identical even when a printed condition changes.
    stripped = {k: v for k, v in item.items() if k != "fight"}
    require(
        stripped == door and ("fight" in item) == (door["reason"] == "at-door"),
        "unmatched appointment",
    )
    c = Counter(starts=1)
    if "fight" not in item:
        return c
    b = item["fight"]
    require(POLICIES[mode] == b["rule"], "mixed policies")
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
    pts["Sildar"] = door["captive"]["point"]
    positions = {tuple(v[:2]): v[2] for v in chapter()["floor"] + chapter()["entry"]}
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
        require(key not in d and roll(seed, n, "H6", *key) == observed, "changed throw")
        d[key] = observed
    for stream, serial, old, after, original, value, *e in b["tape"]:
        require(
            e[0] == "den" and e[1] > 0 and value == roll(seed, e[-2], "one-a", *e),
            "unfunded damage event",
        )
    for choice in b["ties"]:
        face = roll(seed, len(choice["candidates"]), "target-tie", *choice["address"])
        require(
            choice["address"][0] == "H6"
            and face == choice["die"]
            and choice["target"] == choice["candidates"][face - 1],
            "invalid peer selection",
        )
    order = {k: i for i, (k, *_) in enumerate(b["init"])}
    expected = []
    for i, k in enumerate(players):
        expected.append(
            [k, d[0, k, "initiative", "", 0] + sheet[k]["profile"]["stat"][1], i]
        )
    for i, (k, g) in enumerate(guards.items()):
        role = "leaders" if g["label"] == "Goblin Boss" else "lower"
        expected.append([k, d[0, role, "initiative", "", 0] + 2, 10 + i])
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

            return bool(paths(tuple(p), tuple(q)))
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
            if k in players:
                chilled = {
                    name: expiry
                    for name, expiry in chilled.items()
                    if (rd, order[k]) < expiry
                }
            limit = (
                (30 - 10 * int(k in chilled))
                if k in guards
                else sheet[k]["profile"]["speed"]
            )
            shielded.pop(k, None)
        prev = rd, order[k]
        if t == "stand":
            limit -= (sheet[k]["profile"]["speed"] + 1) // 2
            prone.discard(k)
            require(a[0] == limit, "free rise")
        elif t == "walk":
            path, paid, order_phase, left, dash = a
            consistent(
                path[0] == pts[k]
                and path[-1]
                not in [
                    v for key, v in pts.items() if key != k and health.get(key, 1) > 0
                ],
                "overlap",
            )
            total = 0
            for i, j in zip(path, path[1:]):
                offsets = [abs(p - q) for p, q in zip(i, j, strict=True)]
                consistent(
                    positions.get(tuple(j[:2])) == j[2]
                    and max(offsets) == 1
                    and (i[2] == j[2] or i[0] == j[0] == 3),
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
            figures = [q for q, h in health.items() if h > 0 and q not in prone] + [
                "Sildar"
            ]
            consistent(
                mode != "den-ledge"
                and start == pts[k]
                and end == pts[target]
                and set(figures) == set(peopleHere)
                and len(figures) == len(peopleHere),
                "phantom cover",
            )
            blocked = cover(start, end, {tuple(pts[f]) for f in figures})
            consistent(
                rays == blocked and bonus == (5 if rays >= 3 else 2 if rays else 0),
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
            require(
                (name == "Scimitar" and reach <= 5)
                or (name == "Shortbow" and guards[k]["bow"])
                or (name == "Javelin" and not guards[k]["bow"]),
                "wrong weapon",
            )
            require(
                not part
                or guards[k]["label"] == "Goblin Boss"
                and (mod or name == "Scimitar"),
                "extra attack",
            )
            tag = "guard-" + str(part)
            require(
                rollset == [d[rd, k, tag, pc, j] for j in range(1 + abs(adv))]
                and bonus == (2 if name == "Javelin" else 4),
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
                        for j in range(1 + int(high == 20))
                    )
                )
                if mod and adv > 0:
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
            aimed, target, weapon, role, rollset, bonus, plus, ac, hit, harm = a
            defense = screens.pop((rd, k, role, target), 0)
            require(
                ac == guards[target]["armor"] + defense
                and rollset == [d[rd, k, role, target, j] for j in range(len(rollset))],
                "unseen attack",
            )
            high = min(rollset)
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
                and set(q for q, _ in area["avoid"]) == set(players) | {"Sildar"},
                "bad protected actors",
            )
            expected = {
                f for f in guards if health[f] > 0 and pts[f] in area["footprint"]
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
            require(
                die == d[rd, k, "save", target, 0] and die + modif >= dc
                if passed
                else die == d[rd, k, "save", target, 0] and die + modif < dc,
                "bad save outcome",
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
