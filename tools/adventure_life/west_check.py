"""Inspect paired westbound attempts. No unverified death or missing spell becomes a zero."""

import gzip
import json
import os
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest, encode, verify_bundle

from west_run import inputs

source = Path(os.environ["LC"])
home = Path(os.environ["RIDGE"])
entry = Path(os.environ["WATCH_WORK"])


def read(p):
    return json.loads(p.read_bytes())


def packet(home, group, side, j):
    return json.loads(
        gzip.decompress((home / group / side / (str(j) + ".gz")).read_bytes())
    )


def stamp(z):
    return sha256(
        json.dumps(z, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


@cache
def book():
    d = source / "level-one"
    version = (d / "address").read_text()
    verify_bundle(d / version, version)
    plan = read(d / version / "packet.json")
    return plan["selections"] | {"Ref": plan["control"]}


def checklight(a, people):
    c = Counter()
    light = a.get("light")
    if not light:
        require(a["stop"] != "western-window", "missing light")
        return c
    method = light["method"]
    holder = light["id"]
    person = next(x for x in a["opening"] if x["id"] == holder)
    things = dict(person["gear"])
    if method == "Light":
        who, selection, label = json.loads(light["grant"])
        require(
            people[who]["sourceId"] == selection
            and holder == who
            and things.get(light["carried"], 0) > 0
            and json.loads(label)[-1] == "Light"
            and "cantrip" in people[who]["rules"][label]["families"],
            "unknown lamp",
        )
    elif method == "Produce Flame":
        if a["stop"] == "western-window":
            require(
                a["prep"][0][3:6] == ["Produce Flame", "cantrip", None]
                and a["prep"][0][1] == holder,
                "no flame",
            )
    else:
        fuel, before, after = light["fuel"]
        require(
            method in ("Hooded Lantern", "Lamp", "Torch")
            and things.get(light["carried"], 0) > 0
            and (fuel == "Torch") == (method == "Torch")
            and before == after + 1 > 0,
            "empty source",
        )
    c[method] += 1
    return c


def arrival(z, raw, trio, new):
    j, i, seed, owner, grid, edition, _ = z["key"]
    require(
        raw["index"] == j
        and (raw["seed"], raw["role"], raw["ruler"], raw["edition"])
        == (seed, owner, grid, edition)
        and (z["prior"], z["earlier"], z["comparison"])
        == tuple(stamp(q) for q in trio),
        "crossed journey",
    )
    c = Counter(starts=1)
    c[z["stop"]] += 1
    if "entry" not in z:
        require(not z.get("battle"), "encounter from nowhere")
        return c
    opening = {m["id"]: m for m in z["opening"]}
    require(
        len(opening) == 4 and not any(y["dead"] for y in opening.values()),
        "absent original",
    )
    current = {
        name: book()["Ref" if tag.startswith("Ref:") else tag]
        for name, tag in zip(
            ("seat0", "seat1", "seat2", "seat3"), raw["picks"], strict=True
        )
    }
    for k, v in current.items():
        require(v["profile"]["cls"] == opening[k]["job"], "identity")
    c[z["entry"]] += 1
    c["eligibleCrew"] += 1
    time = z["start"]
    for due, id, last, hours in z["care"]:
        require(
            opening[id]["stable"]
            and not opening[id]["hp"]
            and hours == roll(seed, 4, "1A-stable", id, last)
            and last <= z["start"]
            and time <= due == last + 3600 * hours,
            "unfunded wake",
        )
        time = due
        c["wake"] += 1
    for k, start, walk, seconds in z["back"]:
        require(
            opening[k]["point"] == start == walk["start"]
            and walk["paid"] == walk["need"] == sum(r["step"] for r in walk["path"]),
            "bad gathering point",
        )
        time += seconds
    pause = z.get("stopover")
    if pause:
        c["rest"] += 1
        require(
            new
            and pause["start"] == time
            and pause["since"] == time + pause["seconds"]
            and pause["end"] == time + 3600 + 2 * pause["seconds"]
            and pause["need"],
            "wrong hour",
        )
        time = pause["end"]
        require(
            len(pause["payments"]) == len({q[0] for q in pause["payments"]}) == 4,
            "missing witness",
        )
        for name, faces, con, pre, d, after, eid in pause["payments"]:
            v = opening[name]
            require(
                pre[0] == max(1, v["hp"])
                and pre[1] == v["hd"]
                and pre[2] == v["slots"]
                and pre[1] - after[1] == len(d)
                and pre[9:11] == after[9:11],
                "wrong Hit Dice",
            )
            require(
                d == [roll(seed, faces, "H2-shelter", name, t) for t in range(len(d))]
                and after[0] == min(v["max"], pre[0] + sum(max(1, n + con) for n in d)),
                "recovery without dice",
            )
            c["gained"] += after[0] - pre[0]
            c["dice"] += len(d)
            if after[2] != pre[2]:
                require(
                    v["job"] == "Warlock"
                    or v["job"] == "Wizard"
                    and dict(v["gear"]).get("Spellbook"),
                    "new slot",
                )
                c["slotGain"] += sum(after[2]) - sum(pre[2])
    c.update(checklight(z, current))
    if z["stop"] != "western-window":
        return c
    require(
        z["light"]["from"]
        == z["depart"]
        == time + (12 if z["light"]["method"] in ("Lamp", "Hooded Lantern") else 6)
        and z["depart"] < 259200
        and z["light"]["until"] > z["depart"],
        "clock",
    )
    c["one"] = int(any(w["hp"] == 1 for w in z["party"]))
    c["injured"] = int(any(w["hp"] * 2 <= w["max"] for w in z["party"]))
    c["blessed"] = int(any(w["con"] == "Bless" for w in z["party"]))
    return c


def verify(a, x, old, new, *, resumed=None):
    q = {k: v for k, v in x.items() if k not in ("battle", "choosing")}
    require(q == old, "restarted the wrong journey")
    c = Counter()
    if old["stop"] != "western-window":
        require("battle" not in x, "routed past a gap")
        return c
    b = x["battle"]
    seed = b["seed"]
    idx, n, initial, role, grid, edition, _ = x["key"]
    require(
        b["prior"] == x["party"]
        and b["start"] == x["at"] == old["depart"]
        and b["began"]
        == b["start"]
        + b["pace"]
        + 6 * sum(e[1] == "handover" for e in b["lamp"]["events"])
        and seed == roll(initial, 1073741823, "1A-west", 2 if resumed else 1),
        "changed approach",
    )
    c[b["key"]] += 1
    order = {key: i for i, (key, *_) in enumerate(b["initiative"])}
    require(
        len(order) == 7
        and len(b["initiative"]) == 7
        and [e[1] for e in b["initiative"]]
        == sorted((e[1] for e in b["initiative"]), reverse=True),
        "wrong initiative",
    )
    d = {}
    for rd, k, part, name, j, size, v in b["draws"]:
        addr = (rd, k, part, name, j)
        require(
            v == roll(seed, size, "west-lane", *addr) and addr not in d, "changed die"
        )
        d[addr] = v
    for stream, serial, prev, following, observed, value, *e in b["tape"]:
        require(
            e[0] == "western" and e[1] > 0 and value == roll(seed, e[-2], "one-a", *e),
            "changed death check",
        )
    for e in x["choosing"]:
        n = roll(seed, len(e["candidates"]), "target-tie", *e["address"])
        require(n == e["die"] and e["target"] == e["candidates"][n - 1], "tie")
    money = {q["id"]: q["slots"][:] for q in b["prior"]}
    who = {m["id"]: m for m in b["prior"]}
    due = Counter()
    reactions = Counter()
    paid = set()
    for t, k, dest, name, via, rank, pre, after, grant, ch in b["fees"]:
        owner, sid, pointer = json.loads(grant)
        tag = a["picks"][int(k[-1])]
        sheet = book()[tag] if not tag.startswith("Ref:") else {}
        require(
            owner == k
            and sid == sheet.get("sourceId")
            and pointer in sheet["rules"]
            and json.loads(pointer)[-1] == name
            and via in sheet["rules"][pointer]["families"]
            and money[k] == pre,
            "wrong spell",
        )
        at = t - a["arrival"]
        require(
            (at, k, ch) not in paid and b["began"] <= at <= b["at"], "duplicate window"
        )
        paid.add((at, k, ch))
        if via == "slot":
            require(rank == 1 and pre[0] > 0, "slot")
            money[k][0] -= 1
            c["spent"] += 1
        else:
            require(via == "cantrip" and rank is None, "free resource")
        require(money[k] == after, "wrong debit")
        if name == "Shield":
            reactions[k, at] += 1
        else:
            due[at, k, dest, name] += 1
    people = {g["id"]: g["hp"] for g in b["prior"]}
    exposed = {}
    checked = set()
    processed = set()
    lay = {g["id"]: g["lay"] for g in b["prior"]}
    arrows = {g["id"]: g["ammo"] for g in b["prior"]}
    gear = {g["id"]: dict(g["gear"]) for g in b["prior"]}
    queue = []
    hitpoints = {"serpent": 11, "bridge": 10 if edition == "XMM" else 7}
    pending = None
    sent = 0
    fallen = False
    if resumed:
        require(
            not resumed["water"]
            and not resumed["snake"]
            and (resumed["spent"] == 2 or not resumed["watch"])
            and resumed["alarm"] == b["alarm"],
            "unresolved hazard",
        )
        hitpoints["serpent"] = 0
        hitpoints["bridge"] = resumed["watch"]
        sent = resumed["spent"]
        fallen = resumed["disrupted"]
    last = (0, 0)
    for rd, t, k, action, *items in b["moves"]:
        require(
            last <= (rd, order[k])
            and t == b["began"] + 6 * (rd - 1) + 6 * order[k] // 7,
            "time jump",
        )
        last = rd, order[k]
        if action == "cast":
            name, to, pre, after = items
            require(due[t, k, to, name] == 1, "missing payment")
            due[t, k, to, name] -= 1
            if name == "Magic Missile":
                c["darts"] += 1
        elif action == "missile":
            label, left = items
            require(gear[k].get(label, 0) > 0, "missing weapon")
            if label.endswith("bow"):
                arrows[k] -= 1
                require(arrows[k] == left >= 0, "arrows")
            else:
                gear[k][label] -= 1
                require(gear[k][label] == left >= 0, "missing thrown weapon")
        elif action == "available":
            c["offer"] += 1
            c["hold"] += int(items[3])
            require(items[4] > 0, "no spell available")
        elif action == "impact":
            whohit, prior, amount, after, method = items
            require(
                hitpoints[whohit] == prior and after == max(0, prior - amount),
                "wrong defender",
            )
            hitpoints[whohit] = after
        elif action == "bite":
            pc, faces, edge, armor, first, shield, hit, cut, venom, saved = items
            require(
                k == "serpent"
                and hitpoints[k] > 0
                and people[pc] > 0
                and faces == [d[rd, k, "bite", pc, j] for j in range(len(faces))]
                and len(faces) == 1 + abs(edge),
                "invented bite",
            )
            face = max(faces) if edge > 0 else min(faces)
            require(
                first == (face == 20 or face != 1 and face + 6 >= armor)
                and hit
                == (face == 20 or face != 1 and face + 6 >= armor + 5 * int(shield)),
                "bad hit",
            )
            if shield:
                reactions[pc, t] -= 1
            if hit:
                crit = 1 + int(face == 20)
                require(
                    cut == 4 + sum(d[rd, k, "piercing", pc, j] for j in range(crit)),
                    "fang",
                )
                n = sum(
                    d[rd, k, "poison", pc, j]
                    for j in range(3 if edition == "MM" else crit)
                )
                require(
                    venom == (n // 2 if saved else n)
                    and (not saved or edition == "MM"),
                    "wrong venom",
                )
            else:
                require(not cut and not venom, "damage on miss")
        elif action == "save" and items[0] == "rubble-save":
            kind, pc, natural, add, mod, dc, ok = items
            unit = book()[
                a["picks"][int(pc[-1])]
                if not a["picks"][int(pc[-1])].startswith("Ref:")
                else "Ref"
            ]["profile"]
            require(
                pc in exposed
                and pc not in checked
                and people[pc] > 0
                and d[rd, k, kind, pc, 0] == natural
                and dc == 10
                and mod == unit["save"][1]
                and add == d.get((rd, k, kind + "-bless", pc, 0), 0)
                and ok == (natural + mod + add >= dc),
                "invalid collapse save",
            )
            checked.add(pc)
            if ok:
                exposed[pc] //= 2
        elif action == "injury":
            why, pc, prior, temp, harm, after, remaining, dead = items
            require(
                people[pc] == prior
                and after == max(0, prior - max(0, harm - temp))
                and remaining == max(0, temp - harm),
                "unbalanced damage",
            )
            if why == "rubble":
                require(
                    pc in exposed
                    and pc not in processed
                    and exposed[pc] == harm
                    and (prior > 0) == (pc in checked),
                    "wrong rock damage",
                )
                processed.add(pc)
            if prior > 0 and not after:
                c["fallen-" + why] += 1
            people[pc] = after
        elif action == "protect":
            member, prior, n, after, left = items
            require(
                people[member] == prior
                and prior + n == after <= who[member]["max"]
                and lay[k] == n + left
                and left >= 0,
                "on-site pool",
            )
            people[member] = after
            lay[k] = left
        elif action == "recover":
            method, member, reach, amt, hp, left = items
            require(
                people[member] == 0
                and reach <= (60 if method == "Healing Word" else 5)
                and hp == min(amt, who[member]["max"]),
                "remote healing",
            )
            if method == "Lay on Hands":
                require(lay[k] == amt + left and left >= 0, "lay")
                lay[k] = left
            else:
                require(
                    any(
                        row[1:4] == [t, k, "cast"] and row[4:6] == [method, member]
                        for row in b["moves"]
                    ),
                    "unpaid aid",
                )
            people[member] = hp
            c["revivals"] += 1
        elif action == "death":
            require(
                people[k] == 0 and items[2] == int(items[0] == 20),
                "unauthorized return",
            )
            people[k] = items[2]
        elif action == "message":
            index, witness, feet = items
            require(
                k == "bridge"
                and index == sent + 1 <= 2
                and not pending
                and hitpoints["bridge"]
                and feet == (30 if grid == "alternating" else 25),
                "relay",
            )
            pending = rd
        elif action == "loosen":
            require(pending == rd - 1 and k == "pool", "early erosion")
        elif action == "flood":
            require(
                pending == rd - 2
                and k == "pool"
                and items[0] == sent + 1
                and any(w[0] == rd - 1 and w[3] == "loosen" for w in b["moves"]),
                "wrong flood timing",
            )
            pending = None
            sent += 1
            c["exposed"] += len(items[1])
        elif action == "collapse":
            require(
                not fallen
                and k in items[2]
                and not any(u in items[2] for u in queue)
                and items[1] == sum(d[rd, k, "rubble", k, h] for h in (0, 1)),
                "collapse mismatch",
            )
            fallen = True
            c["collapse"] += 1
            exposed = dict.fromkeys(items[2], items[1])
        elif action == "west":
            pc, path, cost, rank, left = items
            require(
                pc == k
                and pc not in queue
                and people[k] > 0
                and rank == len(queue)
                and path[-1] == [6, 5]
                and left >= 0,
                "unearned passage",
            )
            queue.append(k)
        elif action == "walk":
            pc, path, cost, rank, left = items
            if k in queue:
                require(queue.pop(rank) == k, "wrong queue")
    require(processed == set(exposed), "missing exposed member")
    final = {q["id"]: q for q in b["final"]}
    require(
        queue == b["queue"]
        and bool(pending) == bool(b["water"])
        and sent == b["spent"]
        and fallen == b["disrupted"],
        "wrong position",
    )
    require(all(not v for v in [*due.values(), *reactions.values()]), "unmatched spell")
    for k, v in final.items():
        require(
            (v["hp"], v["lay"], v["slots"], v["ammo"], dict(v["gear"]))
            == (people[k], lay[k], money[k], arrows[k], gear[k]),
            "end balance",
        )
    if b["key"] == "upper":
        require(
            len(queue) == 4
            and min(people.values()) > 0
            and not b["water"]
            and not b["snake"],
            "unsettled crossing",
        )
    require(
        hitpoints["serpent"] == b["snake"] and hitpoints["bridge"] == b["watch"],
        "changed foe",
    )
    c["floods"] = sent - (resumed["spent"] if resumed else 0)
    c["dead"] = len(b["fallen"])
    return c


def totals():
    rows = defaultdict(Counter)
    counts = defaultdict(Counter)
    verified = {}
    matched = defaultdict(Counter)
    for side, orig in (
        ("ranged", source),
        ("close", source / "history-first" / "near-travel"),
    ):
        views = ("first", "rested", "torches-first", "torches-rested")
        attest = defaultdict(list)
        for j in range(572):
            initial = json.loads(
                gzip.decompress((orig / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            outer = [
                packet(entry, key, side, j)
                for key in ("return-one", "revisit", "symmetric")
            ]
            tests = []
            for tag in views:
                pack = packet(home, tag, side, j)
                attest[tag].append([j, digest(pack)])
                tests.append(pack)
            current = {}
            for i, (raw, old, new, a, b) in enumerate(
                zip(initial, *tests, strict=True)
            ):
                trio = [g[i] for g in outer]
                try:
                    for stage, v, played in (
                        ("immediate", old, a),
                        ("protected", new, b),
                    ):
                        r = arrival(v, raw, trio, stage == "protected")
                        choice = verify(raw, played, v, stage == "protected")
                        r.update(choice)
                        key = side, stage, raw["edition"], raw["ruler"], raw["role"]
                        current[key] = r
                        for wave in ("all", j // 286 + 1):
                            rows[key + (wave,)].update(r)
                    k = side, raw["edition"], raw["ruler"], raw["role"]
                    compare = counts[k]
                    if not new.get("stopover"):
                        require(old == new and a == b, "unrelated result changed")
                        compare["identical"] += 1
                    else:
                        require(
                            old["opening"] == new["opening"]
                            and old["back"] == new["back"]
                            and old["start"] == new["start"]
                            and old["care"] == new["care"]
                            and old["key"] == new["key"],
                            "changed earlier decision",
                        )
                        compare["rested"] += 1
                    compare[
                        str(int(a.get("battle", {}).get("key") == "upper"))
                        + str(int(b.get("battle", {}).get("key") == "upper"))
                    ] += 1
                except Exception:
                    print(side, j, i, stage, flush=True)
                    raise
            require(len(current) == 16, "missing condition")
            for (ss, how, ed, ruler, role), item in current.items():
                if role != "Cleric":
                    continue
                other = current[ss, how, ed, ruler, "Ref"]
                for col in ("upper", "western-window", "loss", "stable"):
                    matched[ss, how, ed, ruler, col][
                        str(int(item[col] > 0)) + str(int(other[col] > 0))
                    ] += 1
        for tag in views:
            run = read(home / tag / side / "ready.json")
            require(
                run["policy"] == "restore"
                and run["pause"] == ("actual" if tag.endswith("rested") else "none")
                and run["variant"] == side
                and run["source"] == (orig / "level-one" / "address").read_text(),
                "wrong policy",
            )
            require(
                run["proof"] == digest(attest[tag])
                and run["first"] == 0
                and run["last"] == 572
                and not run["eligible"],
                "partial or changed run",
            )
            require(
                run["printed"] == digest(inputs())
                and run["predecessor"] == digest(read(entry / "symmetric-report.json")),
                "print drift",
            )
            verified[side + "-" + tag] = run["proof"]
    result = dict(
        eligible=False,
        parent=digest(read(entry / "symmetric-report.json")),
        printed=digest(inputs()),
        observed=verified,
        summary=[[*k, v] for k, v in rows.items()],
        comparison=[[*k, v] for k, v in counts.items()],
        pairs=[[*k, v] for k, v in matched.items()],
    )
    for k, v in rows.items():
        if k[2:4] == ("XMM", "square") and k[-1] == "all":
            print(k, dict(v))
    (home / "lantern-report.json").write_bytes(encode(result))
    print(digest(result))


if __name__ == "__main__":
    totals()
