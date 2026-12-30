"""Separate equipment, money, merchant visits, custody, combat and rescue. Read back all policies."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from strength.adventure.burden_sheets import kit
from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, choose
from strength.adventure.validation import digest, encode

from again_check import verify as again
from area_legs import post
from check_contact import audit_post
from meet_check import verify
from pack_check import witness
from post_verify import base, examine, read, roster, rows, stamp
from road_village_check import audit
from town_source import CASES, lost, market


@cache
def rules():
    return market()


@cache
def profile(name):
    return kit(name, 1)


def in_time(t):
    return (t + 7 * 3600) % 86400 + 600 <= 13 * 3600


def payment(raw, leg, tr, actors, policy):
    description = next(v for v in rules()["rules"] if v["policy"] == policy)
    c = Counter()
    require(
        tr["credit"] == description["limit"]
        and tr["emptyPurse"]
        and tr["theft"] == description["theft"]
        and tr["policy"] == policy
        and not leg["lootCp"],
        "invented money",
    )
    source = {w["id"]: w for w in leg["before"]}
    after = {w["id"]: w for w in leg["after"]}
    crew = set(leg["crew"])
    require(
        len(tr["entries"]) == len(tr["supply"]) == len(crew) == 4
        and set(source) == set(after) == crew,
        "party changed",
    )
    occupied = {}
    money = Counter()
    body = {}
    stocks = {}
    ammo = {}
    armor = {}
    capacity = {}
    for v in tr["entries"]:
        k = v["id"]
        name = source[k]["cls"]
        i = int(k[-1])
        sheet = profile(name)
        require(
            k not in body
            and name == raw["picks"][i].split(":")[0]
            and v["lostCash"] == sheet["coins"],
            "wrong purse",
        )
        gear = [[n, num] for n, num, m in sheet["items"]]
        require(
            v["before"][0] == k
            and gear == v["before"][1]
            and raw["after"][i][6] == v["before"][2],
            "free equipment",
        )
        kept = []
        missing = []
        for row in sheet["items"]:
            label, n, m = row
            wearing = label in (sheet["armor"], "Shield", "Traveler's Clothes", "Robe")
            large = label.endswith("'s Pack") or (
                label
                in (
                    "Greataxe",
                    "Longbow",
                    "Quarterstaff",
                    "Longsword",
                    "Spear",
                    "Shortbow",
                    "Quiver",
                    "Arrows (20)",
                )
                and m >= 100
            )
            preserve = tr["theft"] != "strip" and (
                wearing or tr["theft"] == "bulk" and large
            )
            (kept if preserve else missing).append(row)
        body[k] = sum(row[2] for row in kept)
        capacity[k] = sheet["normal100"]
        stocks[k] = {q: z for q, z, _ in kept}
        ammunition = raw["after"][i][6] if "Arrows (20)" in stocks[k] else 0
        ammo[k] = ammunition
        stats = actors["Ref" if name == "Ref" else raw["picks"][i]]["profile"]["stat"]
        unarmored = (
            10
            + stats[1]
            + (stats[4] if name == "Monk" else stats[2] if name == "Barbarian" else 0)
        )
        armor[k] = (
            sheet["baseAC"]
            if sheet["armor"] in stocks[k]
            else unarmored + 2 * int("Shield" in stocks[k])
        )
        require(
            v["kept"] == kept
            and v["missing"] == missing
            and v["mass"] == body[k]
            and v["after"]
            == [k, [[q, z] for q, z, _ in kept], ammunition, armor[k], None, None],
            "restored stolen item",
        )
    for v in tr["purchases"]:
        k = v["by"]
        n = v["count"]
        item = v["name"]
        price = rules()["goods"][item]
        vendor = v["shop"]
        require(
            k in stocks
            and item not in stocks[k]
            and n == (10 if item == "Torch" else 1)
            and v["cp"] == n * price["cp"]
            and vendor == price["shop"]
            and (vendor != "barthen" or price["cp"] <= 2500),
            "invalid merchant",
        )
        require(v["mass"] == n * price["lb"] * 100, "wrong load")
        body[k] += v["mass"]
        stocks[k][item] = n
        money[vendor] += v["cp"]
        if item == "Shield":
            require(profile(after[k]["cls"])["shield"], "untrained shield")
            armor[k] += 2
        if item == "Arrows (20)":
            ammo[k] = 20
        if item == "Amulet":
            require(after[k]["symbol"] == k, "lost symbol")
            c["amulets"] += 1
    require(
        sum(money.values()) == tr["loan"] <= tr["credit"]
        and len(money) == len(tr["vendors"]),
        "unfunded loan",
    )
    c["principalCP"] += tr["loan"]
    c["borrowed"] += bool(tr["loan"])
    require(
        [x[0] for x in tr["vendors"]]
        == [k for k in ("barthen", "linene") if money[k] > 0],
        "second counter",
    )
    t = tr["start"]
    require(
        t == next(x[0] for x in leg["memo"] if x[1] == "news")
        and leg["mode"] == "robbed",
        "spent on road",
    )
    for shop, begin, finish, expense in tr["vendors"]:
        if shop == "linene":
            t += 300
        since = (t + 7 * 3600) % 86400
        expected = t if in_time(t) else t + 86400 - since
        require(
            begin == expected
            and finish == begin + 600
            and in_time(begin)
            and (finish, "issue-equipment", shop) in map(tuple, leg["memo"])
            and money[shop] == expense,
            "unpaid shopping",
        )
        require(
            all(x["received"] == finish for x in tr["purchases"] if x["shop"] == shop),
            "uncollected order",
        )
        t = finish + (300 if shop == "linene" else 0)
    t += 6 * int(any(a["name"] == "Shield" for a in tr["purchases"]))
    if t > tr["start"] and any(a["name"] == "Shield" for a in tr["purchases"]):
        require(
            [
                t,
                "don-shield",
                [a["by"] for a in tr["purchases"] if a["name"] == "Shield"],
            ]
            in leg["memo"],
            "free shield",
        )
    require(t == tr["end"] and t <= leg["at"], "equipment time")
    for hold, mass, cap, ac in tr["supply"]:
        k = hold[0]
        require(
            k not in occupied
            and stocks[k] == dict(hold[1])
            and hold[2] == ammo[k]
            and hold[4] == (k if "Amulet" in stocks[k] else None)
            and not hold[5]
            and armor[k] == ac == after[k]["armor"]
            and cap == capacity[k]
            and mass == body[k] <= cap,
            "new supplies",
        )
        occupied[k] = mass
        require(
            after[k]["arrows"] == ammo[k]
            and after[k]["symbol"] == hold[4]
            and not after[k]["hands"],
            "replenished after rest",
        )
        if {"Shortbow", "Longbow"} & set(stocks[k]):
            require({"Quiver", "Arrows (20)"} <= set(stocks[k]), "no ammunition")
    require(occupied == body, "lost carrier")
    return c, body


def raid(r, band):
    names = [f"road-goblin-{i}" for i in range(1, 5)]
    hp = dict.fromkeys(names, 10 if r["edition"] == "XMM" else 7)
    down = {}
    for _, at, by, event, t in r["tape"]:
        if event != "hurt":
            continue
        k, _, was, harm, after, captured = t
        require(
            k not in down
            and hp[k] == was > 0
            and after == (1 if captured else max(0, was - harm))
            and (not captured or harm >= was),
            "enemy hp",
        )
        hp[k] = after
        if captured:
            down[k] = at + 180
    require(
        [v[0] for v in r["foes"]] == names and r["result"] == "robbed", "wrong band"
    )
    crew = []
    asleep = []
    dead = []
    tags = set()
    for k, value, tag, eta, _ in r["foes"]:
        require(value == hp[k] and eta == down.get(k), "changed enemy")
        if k in down:
            require(tag == "unconscious", "free traveler")
            asleep.append([k, value, eta])
        elif value:
            tags.add(tag)
            crew.append([k, value])
        else:
            require(tag == "dead", "raised")
            dead.append(k)
    require(crew and tags in ({"standing"}, {"dead"}), "mixed enemy versions")
    left = r["now"] + 6
    post_at = left + 6000
    require(
        band
        == dict(
            crew=crew,
            down=asleep,
            fallen=dead,
            left=left,
            post=post_at,
            by=crew[0][0],
            reported=post_at + 66,
            back=post_at + 126,
            news="ambush-won",
        ),
        "incorrect road report",
    )
    return Counter(
        returning=len(crew),
        down=len(asleep),
        roadDead=len(dead),
        oldTag=len(crew) if "dead" in tags else 0,
    )


def chase(v, r, i, snap, actors, old, load):
    first = v["post"]["stop"] == "wolf-released"
    later = bool(snap and snap["stop"] == "wolf-released")
    require(
        ("wolves" in v) == (first or later) and not (first and later),
        "wrong kennel trigger",
    )
    if not first and not later:
        return Counter()
    wolf = v["wolves"]
    actual = wolf["result"]
    require(
        wolf["visit"] == (1 if first else 2) and actual["rule"] == "defend",
        "different visit",
    )
    if first:
        z = witness(
            r,
            i,
            v["contact"],
            v["trail"],
            v["scout"],
            v["post"],
            actual,
            actors,
            old,
            current_load=load,
        )
        require(not z["receipt"] and not z["later-both"], "changed cargo")
    else:
        z = witness(
            dict(r, seed=snap["seed"]),
            i,
            snap["contact"],
            dict(crew=v["trail"]["crew"], driver=None, mode="reunion"),
            snap["view"],
            snap["next"],
            actual,
            actors,
        )
        require(
            actual["stop"] not in ("post-held", "tending") and not actual.get("beyond"),
            "need second escort review",
        )
    return Counter(
        firstWolves=int(first),
        repeatWolves=int(later),
        packDead=z["dead"],
        packInside=z["later-inside"],
        packContinued=z["continued"],
        packDelivered=z["later-delivered"],
        packCleared=z["post-held"] + z["tending"],
    )


def replay(r, i, old, actors, v, retained):
    policy = v["mode"]
    require(
        not v["eligible"]
        and r["result"] == "robbed"
        and not old["actual"]
        and v["key"][:6]
        == [r["index"], i, r["seed"], r["role"], r["ruler"], r["edition"]],
        "substituted start",
    )
    leg = v["trail"]
    s = v["scout"]
    h = v["contact"]
    fight = v["post"]
    m = v["meeting"]
    final = v["outcome"]
    require(
        leg["mode"] == "robbed"
        and not leg["known"]
        and not leg["helper"]
        and leg["driver"] is None
        and not leg["lootCp"]
        and m["key"] == v["key"]
        and fight["key"] == v["key"],
        "borrowed facts",
    )
    require(
        not m["priorReceipt"]
        and not m.get("wagon")
        and not final.get("home", {}).get("cargo"),
        "unearned delivery",
    )
    if policy == "empty":
        require(
            "town" not in leg
            and leg == retained[0]
            and s == retained[1]
            and h == retained[2]
            and fight == retained[3],
            "different inventory control",
        )
        c, load = Counter(), None
    else:
        c, load = payment(r, leg, leg["town"], actors, policy)
    c.update(raid(r, v["band"]))
    require(
        v["band"]["back"] <= r["arrival"] + leg["at"]
        and leg["guardReport"] is None
        and m["alert"] is None,
        "future information",
    )
    audit_post(r, leg, s, h["result"])
    evidence = examine(r, i, h, leg, s, fight, actors)
    post(fight, r["ruler"], r["seed"])
    verified = verify(m, r, leg, old, fight)
    require(not verified["signed"] and not verified["returned-cargo"], "wrong wagon")
    snap = final["west"].get("retried")
    if m["status"] == "four-returned":
        require(snap and snap["prior"] == stamp(m), "wrong return")
        again(r, i, h, fight, m, snap, actors)
        post(snap.get("next"), r["ruler"], snap.get("seed")) if snap.get(
            "next"
        ) else None
        c["return"] += 1
    else:
        require(not snap, "unearned return")
    require(
        v["initial"]
        == dict(key=v["key"], attempt=m["status"], **{"from": stamp(fight)})
        and v["remainder"] == dict(key=v["key"], receipt=False, mode=policy),
        "wrong origin",
    )
    z = audit(r, [m, v["initial"], v["remainder"]], fight, final, current_load=load)
    c.update(chase(v, r, i, snap, actors, old, load))
    if "scene" in final.get("high", {}):
        scene = final["high"]["scene"]
        c["inH8"] += 1
        c["alertH8"] += int(scene["foreseen"])
        c["ownMessenger"] += int(
            scene["alarms"][1] is not None and scene["alarms"][1] <= scene["now"]
        )
    require(not z["signed"] and z["robbery"] and not z["both"], "false handoff")
    for k in (
        "starts",
        "upper",
        "inside",
        "parley",
        "water",
        "upperFight",
        "delivered",
        "released",
        "living",
        "wolfOpen",
    ):
        c[k] += z[k]
    c.update(
        mouth=int(leg["stop"] == "mouth"),
        held=evidence["post-held"],
        firstFight=evidence["entered"],
        dead=evidence["dead"],
        firstLoss=evidence["anyDeath"],
        stopped=evidence["no-actor"],
        light=int(bool(s.get("light"))),
        snare=evidence["cord-not-certified"],
    )
    return c


def evaluate(where):
    actors = roster()
    cfg = rules()
    groups, code = lost(base)
    source = read(where / "proof.json")
    require(
        source["source"] == digest(cfg)
        and cfg == read(where / "sites.json")
        and not source["sample"]
        and code == source["cases"]
        and not source["eligible"],
        "bad input ledger",
    )
    table = defaultdict(Counter)
    reports = []
    faults = {}
    rescues = []
    for j, indices in groups:
        r = rows(base, "road-2", j)["rows"]
        old = rows(base, "intake-2", j)
        fixed = [rows(base, n, j) for n in ("to-entrance-3", "scouting-2")] + [
            rows(base / "watch-results" / n, "ranged", j) for n in ("expiry", "travel")
        ]
        data = json.loads(gzip.decompress((where / f"{j}.gz").read_bytes()))
        reports.append([j, digest(data)])
        require(len(data) == len(indices) * len(CASES), "lost setting")
        pool = {mode: {} for mode in MODES}
        for i in range(8):
            x = r[i]
            pool[x["ruler"]][x["role"], x["edition"]] = i

        def verify_group(
            mode, key, i, j=j, r=r, old=old, indices=indices, data=data, fixed=fixed
        ):
            if i not in indices:
                return
            for num, label in enumerate(CASES):
                event = data[len(CASES) * indices.index(i) + num]
                try:
                    require(event["mode"] == label, "mislabelled loan")
                    result = replay(
                        r[i], i, old[i], actors, event, [k[i] for k in fixed]
                    )
                except Exception:
                    print(j, i, label, flush=True)
                    raise
                if result["delivered"] or result["packDelivered"]:
                    final = (
                        event["outcome"]
                        if result["delivered"]
                        else event["wolves"]["result"]["beyond"]["result"]
                    )
                    home = final["home"]
                    require(
                        home["guide"]["location"] == "village"
                        and not home["cargo"]
                        and home["released"] <= home["at"],
                        "unproved rescue",
                    )
                    sale = event["trail"].get("town", {})
                    rescues.append(
                        dict(
                            position=event["key"][:6],
                            mode=label,
                            source=digest(event),
                            purchase=sale.get("purchases", []),
                            loan=sale.get("loan", 0),
                            alarm=final["high"]["scene"]["alarms"],
                            presented=home["presented"],
                            released=home["released"],
                            at=home["at"],
                            guide=home["guide"],
                            actors=[[w["job"], w["hp"]] for w in home["after"]],
                            cargo=home["cargo"],
                        )
                    )
                for batch in ("all", 1 + j // 286):
                    table[mode, key[1], key[0], label, batch].update(result)

        verdict = choose(pool, verify_group)
        if verdict["quarantined"]:
            faults[str(j)] = verdict["quarantined"]
    require(
        len(groups) == len(reports)
        and source["starts"] == 572
        and source["affected"] == sum(len(a) for _, a in groups)
        and source["actors"] == (base / "level-one/address").read_text(),
        "wrong cohort",
    )
    require(source["observed"] == digest(reports), "missing merchant")
    for k, c in table.items():
        if k[:2] == ("square", "XMM") and k[-1] == "all":
            print(k, c)
    out = dict(
        eligible=False,
        rescues=rescues,
        primary="alternating" if faults else "square",
        quarantined=faults,
        source=source,
        settings=cfg["rules"],
        rows=[[*k, v] for k, v in table.items()],
    )
    target = where / "result.json"
    if target.exists():
        require(target.read_bytes() == encode(out), "changed readback")
    else:
        with target.open("xb") as f:
            f.write(encode(out))
    print(digest(out))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]))
