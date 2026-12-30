"""One independent witness for each real evacuation and return. No class is imputed."""

import gzip
import json
from collections import Counter, defaultdict
from functools import cache
from math import ceil

from strength.adventure.chain_catalog import read as printed
from strength.adventure.grid_policy import MODES, choose, consistent

from west_check import (
    book,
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
    verify,
)
from west_geometry import scene
from west_run import supplies

LIMIT = 3 * 86400


@cache
def kits():
    return {
        x["name"]: " ".join(x["entries"])
        for x in printed("items.json", "/item")
        if x.get("source") == "XPHB" and x["name"].endswith("'s Pack")
    }


def people(road):
    return {
        f"seat{i}": book()["Ref" if x.startswith("Ref:") else x]
        for i, x in enumerate(road["picks"])
    }


def distance(a, b):
    return max(abs(x - y) for x, y in zip(a, b, strict=True))


def cost(path, grid, rank):
    n = 0
    steps = 5 * rank
    for p, q in zip(path, path[1:]):
        consistent(distance(p, q) == 1, "carried through a wall")
        diagonal = p[0] != q[0] and p[1] != q[1]
        steps += (
            5
            + 5 * int(diagonal and grid == "alternating" and n % 2)
            + 5 * int(q in ([10, 6], [8, 6]))
        )
        n += int(diagonal)
    return steps


def check_transport(row, m, road):
    require(
        m["key"] == row["key"] and m["earlier"] == stamp(row) and not m["eligible"],
        "mixed entries",
    )
    d = Counter(starts=1)
    d[m["reason"]] += 1
    if "carry" not in m:
        require(
            "wakes" not in m
            and m["reason"]
            not in ("awake-at-cover", "survivors-at-cover", "awake-later"),
            "unverified rescue",
        )
        require(
            (m["reason"] == "already-up")
            == (row.get("battle", {}).get("key") == "upper"),
            "lost original upper",
        )
        return d
    b = row["battle"]
    require(
        b["key"] in ("stable", "loss")
        and not b["water"]
        and not b["snake"]
        and (not b["watch"] or b["spent"] == 2),
        "pending threat",
    )
    c = m["carry"]
    grid = row["key"][4]
    crew = {w["id"]: w for w in b["final"] if not w["dead"]}
    require(
        len(crew) == len(m["moved"]) == len(c["entries"])
        and set(m["moved"]) == set(crew),
        "wrong number",
    )
    living = {k for k, g in crew.items() if g["hp"]}
    patients = set(crew) - living
    require(
        living and patients and all(crew[k]["stable"] for k in patients),
        "absent or dying",
    )
    require(
        m["start"] == b["at"] and c["clear"] < LIMIT and c["clear"] < c["until"],
        "time outside",
    )
    sheet = people(road)
    last = {}
    prone = set()
    for _, at, k, t, *v in b["moves"]:
        if t == "injury" and not v[5]:
            last.pop(v[1], None)
            prone.add(v[1])
        if t == "swept":
            prone.add(v[0])
        if t == "stand":
            prone.discard(k)
        if t == "recover":
            last.pop(v[1], None)
        if t == "save" and v[0] == "rubble-save" and not v[6]:
            prone.add(v[1])
        if t == "death":
            if v[2]:
                last.pop(k, None)
            elif v[5]:
                last[k] = at
        if t == "first-aid" and v[2]:
            last[v[0]] = at
    take = c.get("pickup")
    at = b["at"]
    light = b["lamp"]
    prior = next((v for v in reversed(light["events"]) if v[1] == "relit"), None)
    require(
        c["source"] == (prior[4] if prior else row["light"]["method"])
        and c["until"] == (prior[6] if prior else row["light"]["until"])
        and not light["extinct"],
        "invisible route",
    )
    if take:
        k = take["by"]
        require(
            light["physical"]
            and not light["holder"]
            and take["spot"] == light["ground"]
            and take["point"] == crew[k]["point"]
            and k in living - set(b["queue"])
            and k == c["held"]
            and distance(take["point"], take["spot"]) <= 1
            and take["stow"] == take["take"] == 6,
            "unreachable lamp",
        )
        at += 12
        d["pickup"] += 1
    else:
        require(c["held"] == light["holder"] and c["held"] in crew, "lost light")
    P = c["plan"]
    roster = {a["id"]: a for a in c["entries"]}
    require(roster.keys() == crew.keys(), "missing carrier")
    for k, v in roster.items():
        a = crew[k]
        profile = sheet[k]["profile"]
        hands = (
            2
            - int(dict(a["gear"]).get("Shield", 0) > 0)
            - int(k == c["held"] and c["source"] != "Light")
        )
        require(
            v["point"] == a["point"]
            and v["pace"] == profile["speed"]
            and v["rank"] == (b["queue"].index(k) if k in b["queue"] else 0)
            and v["hand"] == (hands > 0 and k in living)
            and v["up"] == (k in living)
            and v["rise"] == (ceil(profile["speed"] / 2) if k in prone else 0),
            "incorrect member",
        )
    assigned = {}
    require(
        {q["patient"] for q in P["pairs"]} == patients
        and len(P["pairs"]) == len(patients),
        "unaccompanied",
    )
    for q, paid in zip(P["pairs"], c["packaging"], strict=True):
        k, v = q["by"], q["patient"]
        carrier = roster[k]
        require(
            carrier["hand"]
            and k not in assigned
            and q["pace"] == carrier["pace"]
            and q["from"] == carrier["point"]
            and q["to"] == crew[v]["point"]
            and q["hold"] == 6,
            "hand or identity",
        )
        assigned[k] = q
        steps = cost(q["path"], grid, carrier["rank"])
        consistent(
            q["path"][0] == q["from"]
            and q["path"][-1] == q["end"]
            and distance(q["end"], q["to"]) == 1
            and q["paid"] == steps
            and q["reach"] == 6 * ceil((steps + carrier["rise"]) / carrier["pace"]),
            "out of reach",
        )
        require(paid == [k, v, q["reach"], 6, 6, 6], "missing preparation")
        at += sum(paid[2:])
    require(
        len(P["costs"]) == len(living) and {q["id"] for q in P["costs"]} == living,
        "missing walk",
    )
    walk = 0
    for q in P["costs"]:
        k = q["id"]
        g = roster[k]
        pair = assigned.get(k)
        steps = cost(q["path"], grid, 0 if pair else g["rank"]) + 120
        need = 6 * ceil((2 * steps if pair else steps + g["rise"]) / g["pace"])
        consistent(
            q["path"][0] == (pair["end"] if pair else g["point"])
            and q["path"][-1] == [10, 12]
            and q["seconds"] == need
            and q["feet"] == steps
            and q["hauling"] == bool(pair),
            "drag or rising cost",
        )
        require(b["disrupted"] or [9, 6] not in q["path"], "skipped ledge")
        walk += need
    require(walk == P["travel"] and at + walk == c["clear"], "unpaid evacuation")
    due = {}
    for k, s, h, w in m["wakes"]:
        require(
            k not in due
            and s == last[k]
            and h == roll(row["key"][2], 4, "1A-west-stable", k, s)
            and w == s + h * 3600
            and w > c["clear"],
            "false awakening",
        )
        due[k] = w
    require(
        due.keys() == patients
        and m["at"] == min(LIMIT, max(due.values()))
        and m["wait"] == m["at"] - c["clear"]
        and len(m["status"]) == len(crew)
        and {t[0] for t in m["status"]} == set(crew),
        "unsettled patient",
    )
    for key, hp, hd, slots, lay, ammo, gear in m["status"]:
        old = crew[key]
        require(
            hp == (old["hp"] or int(due[key] <= m["at"]))
            and [hd, slots, lay, ammo, gear]
            == [old[z] for z in ("hd", "slots", "lay", "ammo", "gear")],
            "free rest or property",
        )
    d["lifted"] += len(patients)
    require(
        m["reason"]
        == (
            "awake-later"
            if m["at"] < max(due.values())
            else "awake-at-cover"
            if len(crew) == 4
            else "survivors-at-cover"
        ),
        "false reunion",
    )
    return d


def check_again(road, row, m, v, style):
    require(
        v["prior"] == stamp(m) and v["key"] == row["key"] and not v["eligible"],
        "different rescue",
    )
    d = Counter(starts=1)
    d[v["reason"]] += 1
    if m["reason"] != "awake-at-cover":
        require(
            v["at"] == m["at"]
            and v["reason"] == m["reason"]
            and "follow" not in v
            and "paid" not in v,
            "illicit reentry",
        )
        return d
    d["awakened"] += 1
    b = row["battle"]
    sheet = people(road)
    hp = {}
    pool = {}
    slots = {}
    meta = {}
    hd = {}
    at = m["at"]
    seed = row["key"][2]
    for k, h, dice, amount, lay, ammo, gear in m["status"]:
        hp[k] = h
        hd[k] = dice
        slots[k] = amount[:]
        pool[k] = lay
        meta[k] = (ammo, gear)
    old = {e["id"]: e for e in b["final"]}
    wind = {k: x["wind"] for k, x in old.items()}
    need = [
        k
        for k in hp
        if hp[k] * 2 <= old[k]["max"] and hp[k] + 2 < old[k]["max"] and hd[k] > 0
    ]
    pause = v.get("pause")
    require(
        (style in ("individual", "shared") and bool(need)) == bool(pause),
        "rest accounting",
    )
    if pause:
        d["short"] += 1
        require(
            need == pause["need"]
            and pause["start"] == pause["since"] == at
            and at + 3600 == pause["end"]
            and not pause["seconds"]
            and len(pause["payments"]) == 4
            and {q[0] for q in pause["payments"]} == set(hp),
            "missing hour or traveler",
        )
        for k, faces, con, pre, draws, after, event in pause["payments"]:
            a = sheet[k]["profile"]
            require(
                pre[:4] == [hp[k], hd[k], slots[k], old[k]["rages"]]
                and pre[4] == wind[k]
                and pre[5] == pool[k]
                and tuple(pre[9:11]) == tuple(after[9:11]) == meta[k]
                and pre[0] > 0
                and a["stat"][2] == con
                and a["hitDieFaces"] == faces,
                "wrong rest starter",
            )
            require(
                len(draws) == int(hp[k] + 2 < a["hp"] and hd[k] > 0)
                and draws
                == [roll(seed, faces, "H4-shelter", k, j) for j in range(len(draws))],
                "unknown die",
            )
            hd[k] -= len(draws)
            hp[k] = min(a["hp"], hp[k] + sum(max(1, n + con) for n in draws))
            require(
                hd[k] >= 0 and after[:2] == [hp[k], hd[k]] and after[5] == pool[k],
                "extra recovery",
            )
            if after[2] != slots[k]:
                require(
                    a["cls"] == "Warlock"
                    or (
                        a["cls"] == "Wizard"
                        and dict(meta[k][1]).get("Spellbook")
                        and not pre[11]
                    ),
                    "free spell slot",
                )
                require(
                    after[2][1:] == slots[k][1:] and 0 < after[2][0] - slots[k][0] <= 1,
                    "invalid recovery",
                )
                d["recoveredSlot"] += 1
            if after[4] != wind[k]:
                require(
                    a["cls"] == "Fighter" and after[4] == wind[k] + 1 <= 2, "extra wind"
                )
            slots[k] = after[2][:]
            wind[k] = after[4]
            d["usedDice"] += len(draws)
            d["fromDice"] += hp[k] - pre[0]
        at += 3600
    new = {t[0] for t in m["wakes"]}
    for t, k, pre, face, remaining, h in v.get("wind", []):
        require(
            style in ("individual", "shared")
            and k in new
            and at == t
            and pre == [wind[k], hp[k]]
            and wind[k] == remaining + 1
            and face == roll(seed, 10, "H4-personal", k)
            and h == min(old[k]["max"], hp[k] + face + 1),
            "bad self aid",
        )
        wind[k] = remaining
        hp[k] = h
        at += 6
        d["wind"] += 1
    at += 12
    visited = set()
    require(style != "retain" or not v["treatment"], "unannounced healing")
    bills = v["paid"][:]
    for p in v["treatment"]:
        name, k, t = p["spell"], p["by"], p["patient"]
        require(
            t in new - visited
            and p["at"] == at
            and p["before"] == [pool[k], slots[k], hp[t]]
            and hp[k]
            and hp[t]
            and 2 * hp[t] <= old[t]["max"],
            "wrong patient or order",
        )
        visited.add(t)
        got = p["given"]
        if name == "Lay on Hands":
            require(
                got == min(old[t]["max"] - hp[t], pool[k])
                and got > 0
                and not p["dice"],
                "bad lay on hands",
            )
            pool[k] -= got
        else:
            require(
                name in ("Cure Wounds", "Healing Word") and bills, "missing payment"
            )
            bill = bills.pop(0)
            require(
                bill[:6] == [road["arrival"] + at, k, t, name, "slot", 1]
                and bill[6] == slots[k]
                and slots[k][0] > 0,
                "missing slot",
            )
            owner, selection, sourceKey = json.loads(bill[8])
            require(
                owner == k
                and selection == sheet[k]["sourceId"]
                and sourceKey in sheet[k]["rules"]
                and json.loads(sourceKey)[-1] == name
                and "slot" in sheet[k]["rules"][sourceKey]["families"],
                "unknown caster",
            )
            slots[k][0] -= 1
            require(slots[k] == bill[7], "wrong payment")
            sides = 4 if name == "Healing Word" else 8
            dice = [roll(seed, sides, "1A-west-camp", k, name, t, i) for i in range(2)]
            require(
                dice == p["dice"] and got == sum(dice) + sheet[k]["profile"]["prime"],
                "unsupported healing",
            )
            d["slots"] += 1
        deficit = old[t]["max"] - hp[t]
        d["gained"] += min(deficit, got)
        d["potential"] += got
        hp[t] += min(deficit, got)
        require(p["after"] == [pool[k], slots[k], hp[t]], "unpaid aid")
        d[name] += 1
        d["self" if t == k else "companion"] += 1
        at += 6
    require(not bills, "extra treatment")
    d["tended"] += int(bool(visited))
    d["seconds"] += at - m["at"]
    if not v.get("relit"):
        require(
            at == v["at"] and v["reason"] == "needs-new-light" and "follow" not in v,
            "unlit departure",
        )
        return d
    l = v["relit"]
    checklight(
        dict(light=l, opening=b["final"], prep=v["ready"], stop="western-window"), sheet
    )
    handoff = l.get("help")
    require(
        l["from"]
        == at
        + (18 if handoff else 12 if l["method"] in ("Lamp", "Hooded Lantern") else 6),
        "early light",
    )
    if handoff:
        k = l["id"]
        owner = handoff["donor"]
        pack = handoff["pack"]
        require(
            style == "shared"
            and owner != k
            and hp[owner] > 0
            and hp[k] > 0
            and l["method"] == "Lamp"
            and "{@item Lamp|" in kits()[l["carried"]]
            and l["until"] == l["from"] + 21600
            and l["dim"] == 45
            and l["bright"] == 15
            and dict(meta[owner][1]).get(pack, 0) > 0
            and "{@item Tinderbox|" in kits()[pack]
            and not any(e[3] == "flood" and owner in e[5] for e in b["moves"]),
            "unsupported shared lamp",
        )
        n = handoff["n"]
        used = int(
            row["light"]["id"] == owner and row["light"].get("fuel", [""])[0] == "Oil"
        )
        require(
            f"{n} flasks of {{@item Oil|" in kits()[pack]
            and l["fuel"] == ["Oil", n - used, n - used - 1]
            and handoff["steps"]
            == [
                [at, k, "prepare"],
                [at + 6, owner, "fuel"],
                [at + 12, owner, "kindle"],
            ],
            "unfunded handover",
        )
        d["lentFuel"] += 1
    elif l.get("fuel"):
        require(
            not any(e[3] == "flood" and l["id"] in e[5] for e in b["moves"]),
            "wet spare",
        )
        fuel, available, left = l["fuel"]
        prior = int(
            row["light"]["id"] == l["id"]
            and row["light"].get("fuel", [None])[0] == fuel
        )
        prior += sum(
            e[1] == "relit" and e[2] == l["id"] and e[4] == "Torch" and fuel == "Torch"
            for e in b["lamp"]["events"]
        )
        require(
            available + prior == (7 if l["method"] == "Hooded Lantern" else 10),
            "double spending fuel",
        )
    require(
        v["legs"]
        == [
            [
                k,
                sheet[k]["profile"]["speed"],
                6 * ceil(120 / sheet[k]["profile"]["speed"]),
            ]
            for k in hp
        ],
        "return path",
    )
    at = l["from"] + max(leg[2] for leg in v["legs"])
    if at >= LIMIT:
        require(
            v["reason"] == "later" and v["at"] == at and not v.get("follow"),
            "late action",
        )
        return d
    require(
        at == v["returned"] < l["until"] and v["at"] == v["follow"]["at"],
        "wrong return time",
    )
    require(
        len(v["party"]) == 4 and {f["id"] for f in v["party"]} == set(hp),
        "cloned helper",
    )
    for m2 in v["party"]:
        k = m2["id"]
        require(
            [hp[k], hd[k], slots[k], pool[k], wind[k], *meta[k]]
            == [m2[x] for x in ("hp", "hd", "slots", "lay", "wind", "ammo", "gear")],
            "unbalanced second visit",
        )
    info = dict(
        key=v["key"], party=v["party"], light=l, stop="western-window", at=at, depart=at
    )
    trial = dict(**info, battle=v["follow"], choosing=v["choices"])
    tally = verify(road, trial, info, True, resumed=b)
    require(v["reason"] == "returned-" + v["follow"]["key"], "different outcome")
    d["returned"] += 1
    d["secondDeaths"] += tally["dead"]
    d["secondSlots"] += tally["spent"]
    d["secondFalls"] += tally["collapse"]
    d["secondAids"] += tally["revivals"]
    return d


def verify_all():
    groups = defaultdict(Counter)
    compare = defaultdict(Counter)
    paired = defaultdict(Counter)
    grid = {k: Counter() for k in MODES}
    errors = {}
    checks = {}
    parent = read(home / "lantern-report.json")
    require(
        read(home / "geometry-final.json")["primary"] == "square"
        and not parent["eligible"],
        "unverified geometry",
    )
    styles = ["retain", "heal", "individual", "shared"]

    def check_grid(ruler, key, obj):
        if obj:
            road, v = obj
            if "follow" in v:
                grid[ruler].update(scene(road, dict(battle=v["follow"])))

    for side, folder in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        proof = defaultdict(list)

        def get(k, j, side=side, proof=proof):
            records = packet(home, k, side, j)
            require(len(records) == 8, "unpaired")
            proof[k].append([j, digest(records)])
            return records

        for j in range(572):
            road = json.loads(
                gzip.decompress((folder / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            for prior in ["first", "rested"]:
                outer = get("torches-" + prior, j)
                rows = get("move-" + prior, j)
                first = get("carry-" + prior, j)
                trials = {k: get(k + "-" + prior, j) for k in styles}
                pair = {}
                terrain = {k: {} for k in MODES}
                for i, (opening, old, original, current) in enumerate(
                    zip(road, outer, first, rows, strict=True)
                ):
                    try:
                        a, b, _, role, ruler, ed, _ = current["key"]
                        require(
                            (a, b) == (j, i)
                            and [role, ruler, ed]
                            == [opening["role"], opening["ruler"], opening["edition"]],
                            "wrong party",
                        )
                        t = check_transport(old, current, opening)
                        if original["reason"] != current["reason"]:
                            require(
                                original["reason"] == "lamp-needed"
                                and current["earlier"] == original["earlier"]
                                and (
                                    (
                                        "pickup" in current.get("carry", {})
                                        and t["pickup"] == 1
                                    )
                                    or (
                                        current["reason"]
                                        in ("blocked-grip", "missing-hands")
                                        and "carry" not in current
                                        and not t["pickup"]
                                        and old["battle"]["lamp"]["ground"] is not None
                                    )
                                ),
                                "unsupported new departure",
                            )
                            t["laterObstacle"] += int("carry" not in current)
                            t["newlyAwake"] += int(
                                current["reason"] == "awake-at-cover"
                            )
                        before = None
                        for label in styles:
                            v = trials[label][i]
                            c = check_again(opening, old, current, v, label)
                            if label == "shared":
                                earlier = trials["individual"][i]
                                if (
                                    earlier["reason"] != "needs-new-light"
                                    or not c["lentFuel"]
                                ):
                                    require(v == earlier, "changed pre-light choice")
                                else:
                                    require(
                                        all(
                                            v[n] == z
                                            for n, z in earlier.items()
                                            if n not in ("at", "reason")
                                        )
                                        and v["relit"]["help"]["steps"][0][0]
                                        == earlier["at"],
                                        "earlier light decision",
                                    )
                            require(
                                "follow" not in v or old["battle"]["key"] == "stable",
                                "second route without rescue",
                            )
                            c["upper"] = int(
                                v["reason"] in ("already-up", "returned-upper")
                            )
                            c["effort"] = c["slots"] + c["secondSlots"]
                            c["deaths"] = (
                                len(old.get("battle", {}).get("fallen", []))
                                + c["secondDeaths"]
                            )
                            key = side, prior, ed, ruler, role
                            terrain[ruler][role, ed, label] = (opening, v)
                            pair[ed, ruler, label, role] = c
                            for wave in (j // 286 + 1, "all"):
                                groups[key + (label, wave)].update(c)
                            if before:
                                change = compare[key + (label,)]
                                change[str(before["upper"]) + str(c["upper"])] += 1
                                change["slotChange"] += c["effort"] - before["effort"]
                                change["deathChange"] += (
                                    c["secondDeaths"] - before["secondDeaths"]
                                )
                            before = c
                        for wave in (j // 286 + 1, "all"):
                            groups[key + ("carry", wave)].update(t)
                    except Exception:
                        print(side, j, i, prior, flush=True)
                        raise
                verdict = choose(terrain, check_grid)
                if verdict["quarantined"]:
                    errors[f"{side}-{prior}-{j}"] = verdict["quarantined"]
                require(len(pair) == 32, "incomplete teams")
                for (ed, ruler, label, role), v in pair.items():
                    if role != "Cleric":
                        continue
                    other = pair[ed, ruler, label, "Ref"]
                    for field in [
                        "upper",
                        "awakened",
                        "returned-upper",
                        "secondDeaths",
                    ]:
                        cell = str(int(v[field] > 0)) + str(int(other[field] > 0))
                        paired[side, prior, ed, ruler, label, field][cell] += 1
        for k, items in proof.items():
            run = read(home / k / side / "ready.json")
            require(
                not run["eligible"]
                and run["proof"] == digest(items)
                and run["first"] == 0
                and run["last"] == 572
                and run["variant"] == side
                and run["pause"] == ("actual" if k.endswith("-rested") else "none")
                and run["policy"] == "restore"
                and run["printed"] == parent["printed"]
                and run["predecessor"] == parent["parent"]
                and run["source"] == (folder / "level-one/address").read_text(),
                "mismatched bundle",
            )
            mode = k.split("-")[0]
            if mode in styles:
                require(
                    run["treatment"]
                    == dict(
                        retain="none",
                        heal="before",
                        individual="individual",
                        shared="individual",
                    )[mode],
                    "policy switch",
                )
            if mode == "shared":
                require(run["equipment"] == supplies(), "wrong equipment edition")
            if mode == "torches":
                require(
                    parent["observed"][side + "-" + k] == run["proof"], "wrong parent"
                )
            checks[side + "-" + k] = run["proof"]
    summary = dict(
        eligible=False,
        predecessor=digest(parent),
        extra=supplies(),
        observed=checks,
        geometry=grid,
        primary="alternating" if errors else "square",
        quarantined=errors,
        groups=[[*k, c] for k, c in groups.items()],
        changes=[[*k, c] for k, c in compare.items()],
        pairs=[[*k, c] for k, c in paired.items()],
    )
    for k, c in groups.items():
        if k[1:4] == ("rested", "XMM", "square") and k[6] == "all":
            print(k, dict(c), flush=True)
    (home / "shelter-pooled.json").write_bytes(encode(summary))
    print(digest(summary))


if __name__ == "__main__":
    verify_all()
