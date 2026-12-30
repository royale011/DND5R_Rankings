"""Verify forward progress to H8 from the same paid approach, with no automatic proof or escort."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from functools import cache
from math import ceil

from strength.adventure.grid_policy import MODES, choose, consistent

from den_bridge import bridge
from den_check import span, stage
from den_lair import lair
from den_rays import area, paths
from west_care_check import people
from west_check import digest, encode, home, packet, read, require, roll, source, stamp


@cache
def landing():
    return bridge()


def walk(q, start):
    positions = area("H7")
    require(q["path"][0] == start and q["path"][-1] == q["p"], "wrong departure")
    distance = phase = 0
    for a, b in zip(q["path"], q["path"][1:]):
        consistent(
            span(a, b, "square") == 5 and positions.get(tuple(b[:2])) == b[2],
            "upper wall",
        )
        if a[0] != b[0] and a[1] != b[1]:
            consistent(
                (a[0], b[1]) in positions and (b[0], a[1]) in positions, "upper corner"
            )
        distance += 5
        phase += int(a[0] != b[0] and a[1] != b[1])
    return distance, phase


def path(q, start, grid):
    d, n = walk(q, start)
    consistent(
        q["phase"] == n and q["paid"] == d + (n // 2) * 5 * int(grid == "alternating"),
        "unpaid leg",
    )
    return q["p"]


def stabilization(e):
    last = {}
    for _, time, k, t, *a in e:
        if t == "foe-attack" and not a[15]:
            last.pop(a[1], None)
        if t == "death" and a[6]:
            last[k] = time
        if t == "heal":
            last.pop(a[0], None)
        if t == "aid" and a[2]:
            last[a[0]] = time
    return last


def check(raw, prev, event, waiting, absent=()):
    c = Counter(starts=1)
    require(
        event["key"] == prev["key"]
        and event["from"] == stamp(prev)
        and not event["eligible"],
        "wrong history",
    )
    code = event["reason"]
    if prev["reason"] != "cleared":
        require(
            code == "previous-stop" and "scene" not in event,
            "advanced through defenders",
        )
        c[code] += 1
        return c
    b = prev["action"]
    c["afterPools"] += 1
    require(
        b["at"] == event["start"] and b["final"] == event["afterContact"],
        "lost patient",
    )
    roster = {w["id"]: w for w in b["final"]}
    if any(q["dead"] for q in b["final"]):
        require(code == "smaller-party" and "scene" not in event, "unpaid replacement")
        c[code] += 1
        return c
    sheets = people(raw)
    grid = raw["ruler"]
    hp = {k: x["hp"] for k, x in roster.items()}
    slots = {k: x["slots"][:] for k, x in roster.items()}
    lay = {k: x["lay"] for k, x in roster.items()}
    pos = {k: x["point"] for k, x in roster.items()}
    rates = {k: x["profile"]["speed"] for k, x in sheets.items()}
    fees = []
    t = b["at"] + 6
    lamp = dict(prev["light"], keeper=b["keeper"])
    ground = b["lastLight"]
    for a in event["aid"]:
        k, z, name = a["by"], a["to"], a["way"]
        require(
            hp[k] > 0
            and not hp[z]
            and roster[z]["stable"]
            and a["from"] == t
            and a["before"] == [lay[k], slots[k]],
            "impossible treatment",
        )
        q = a["path"]
        if q:
            pos[k] = path(q, pos[k], grid)
            if (
                lamp["object"]
                and lamp["keeper"] == k
                and ground is None
                and dict(roster[k]["gear"]).get("Shield")
            ):
                ground = pos[k]
        t += 6 * (max(1, ceil(((q["paid"] if q else 0) + a["rise"]) / rates[k])) - 1)
        consistent(
            t == a["at"]
            and span(pos[k], pos[z], grid) <= (5 if q else 60)
            and bool(paths(tuple(pos[k]), tuple(pos[z]), "H7")),
            "impossible reach",
        )
        require(
            (name == "Healing Word") == (not q) and t < lamp["until"], "wrong method"
        )
        if name == "Lay on Hands":
            amount = min(lay[k], 5)
            require(amount > 0 and not a["rolls"], "no pool")
            lay[k] -= amount
        else:
            require(
                name in ("Healing Word", "Cure Wounds") and slots[k][0] > 0, "no slot"
            )
            dice = [
                roll(
                    prev["scene"]["seed"],
                    4 if not q else 8,
                    "pools-after",
                    k,
                    name,
                    z,
                    i,
                )
                for i in range(2)
            ]
            require(dice == a["rolls"], "bad healing")
            amount = sum(dice) + sheets[k]["profile"]["prime"]
            slots[k][0] -= 1
            fees.append(
                [t + raw["arrival"], k, z, name, "slot", 1, a["before"][1], slots[k][:]]
            )
        hp[z] = min(amount, roster[z]["max"])
        require(
            a["after"] == [lay[k], slots[k]]
            and amount == a["amount"]
            and hp[z] == a["hp"],
            "failed payment",
        )
        c["restored"] += 1
        t += 6
    require(t == event["tended"], "unpaid attention")

    def match(rows, placed):
        require(len(rows) == 4 and {a["id"] for a in rows} == set(roster), "absent")
        for v in rows:
            k = v["id"]
            require(
                (v["hp"], v["slots"], v["lay"], v["point"])
                == (hp[k], slots[k], lay[k], placed[k])
                and all(
                    v[q] == roster[k][q]
                    for q in ("job", "gear", "hd", "ammo", "dead", "rages", "wind")
                ),
                "fresh gear or restoration",
            )

    match(event["afterAid"], pos)
    if not all(hp.values()) and waiting:
        require(
            "wait" in event or code == "unattended" and not any(hp.values()),
            "unproved wait",
        )
        if not any(hp.values()):
            c[code] += 1
            return c
        waiter = event["wait"]
        require(
            waiter["watch"] == [k for k in hp if hp[k]] and waiter["from"] == t,
            "invented watch",
        )
        last = stabilization(b["events"])
        due = [
            [k, last[k], roll(prev["scene"]["seed"], 4, "H7-wake", k, last[k])]
            for k in hp
            if not hp[k]
        ]
        expected = [[*x, x[1] + 3600 * x[2]] for x in due]
        require(expected == waiter["due"], "early wake")
        t = max(t, max(v[3] for v in expected))
        if t >= 259200:
            require(code == "observation-limit" and "scene" not in event, "late scene")
            c[code] += 1
            return c
        c["waited"] += 1
        require(t == waiter["end"], "fresh clock")
        for k, _, _ in due:
            hp[k] = 1
    else:
        require("wait" not in event, "unsanctioned wait")
    if not all(hp.values()):
        require(
            code == "stable-awaits-help" and "scene" not in event, "summoned rescuer"
        )
        c[code] += 1
        return c
    if event["wake"]:
        t += 6
    if event.get("pickup"):
        pick = event["pickup"]
        k = pick["by"]
        require(
            lamp["object"]
            and pick["ground"] == ground
            and pick["from"] == t
            and t < lamp["until"],
            "unearned light",
        )
        pos[k] = path(pick["path"], pos[k], grid)
        consistent(
            span(pos[k], ground, grid) <= 5
            and pick["cost"] == max(1, ceil(pick["path"]["paid"] / rates[k])) * 6,
            "late handoff",
        )
        lamp["keeper"] = k
        ground = None
        t += pick["cost"]
    require(t == event["beforeMarch"], "wrong march time")
    if code in ("needs-light", "observation-limit"):
        require("scene" not in event, "false attack")
        c[code] += 1
        return c
    s = event["scene"]
    if "newLight" in event:
        m = event["newLight"]
        require(
            m["from"] > t and m["id"] in hp and m["until"] > m["from"], "no new light"
        )
        lamp = dict(
            keeper=m["id"],
            name=m["method"],
            until=m["until"],
            object=m["method"] in ("Torch", "Lamp", "Hooded Lantern"),
        )
        t = m["from"]
        ground = None
        c["newLight"] += 1
    require(ground is None and lamp == s["source"], "abandoned light")
    site = lair()
    places = {}
    for i, (k, step, time) in enumerate(event["travel"]):
        consistent(
            path(step, pos[k], grid) == landing()["stairs"]
            and time == 6 * ceil(step["paid"] / rates[k]),
            "unpaid approach",
        )
        t += time
        places[k] = site["deploy"][i]
    t += 12
    match(s["line"], places)
    require(
        t == s["now"] == event["ready"]
        and t < min(259200, lamp["until"])
        and s["seed"] == roll(raw["seed"], 1073741823, "1A-chief-room", 1)
        and s["arrival"] == raw["arrival"],
        "lost time",
    )
    pre = event["beforeFire"]
    require(
        [v[:8] for v in pre if v[4] == "slot"] == fees
        and event["fees"] == pre + event["action"]["resources"],
        "unaccounted slot",
    )
    for v in pre:
        k = v[1]
        owner, sid, key = json.loads(v[8])
        require(
            k == owner
            and sid == sheets[k]["sourceId"]
            and key in sheets[k]["rules"]
            and json.loads(key)[-1] == v[3],
            "bad owner",
        )
    run = b["relay"]["run"]
    alarms = [prev["forewarned"], run["due"] if run else None]
    require(
        alarms == s["alarms"]
        and s["foreseen"] == any(x is not None and x <= t for x in alarms),
        "foreknowledge",
    )
    crew = {g["id"]: g for g in s["roster"]}
    messenger = run["by"] if run else None
    require(
        len(crew) == len(s["roster"]) == 4 - len(absent) + int(bool(run))
        and set(crew)
        == ({"Klarg", "Ripper", "panelA", "panelB"} - set(absent))
        | ({messenger} if run else set()),
        "phantom man",
    )
    for k, g in crew.items():
        require(
            g["point"] == site["ranks"]["courier" if k == messenger else k],
            "wrong position",
        )
        if k == messenger:
            require(
                g["hp"] == run["hp"]
                and g["budget"] == run["budget"]
                and t >= run["due"],
                "spare courier",
            )
        if k == "Klarg":
            version = site["bear"][raw["edition"]]
            require(
                g["hp"] == version["hp"]
                and g["armor"] == version["armor"]
                and g["budget"] == version["hammers"],
                "incompatible chief",
            )
    require(
        event["reason"] == event["action"]["reason"]
        and event["at"] == event["action"]["at"]
        and event["after"] == event["action"]["final"],
        "unconfirmed end",
    )
    v = stage(raw, s, dict(**s, fight=event["action"]), "chief")
    c.update({k: value for k, value in v.items() if k != "starts"})
    c["foreseen"] += s["foreseen"]
    return c


def survey(label, earlier, waiting, lo=0, hi=572):
    old = read(
        home
        / (
            "pool-roles.json"
            if earlier in ("pools-late", "pools-far")
            else "pool-crossings.json"
        )
    )
    require(
        old["primary"] == "square" and not old["quarantined"] and not old["eligible"],
        "parent",
    )
    cfg = read(home / label / "sources.json")
    require(
        cfg["lair"] == lair()
        and cfg["bridge"] == landing()
        and cfg["waitForPatients"] == waiting
        and cfg.get("awaitClash", False) == (earlier == "pools-late")
        and cfg.get("emissary", "courier")
        == ("pool-b" if earlier == "pools-far" else "courier"),
        "new map",
    )
    counts = defaultdict(Counter)
    paired = defaultdict(Counter)
    failures = {}
    signatures = {}
    for side, folder in (
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ):
        observed = []
        start = []
        for j in range(572):
            a = packet(home, earlier, side, j)
            start.append([j, digest(a)])
            if not lo <= j < hi:
                continue
            b = packet(home, label, side, j)
            observed.append([j, digest(b)])
            raw = json.loads(
                gzip.decompress((folder / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            require(len(a) == len(b) == len(raw) == 8, "paired cases")
            group = {m: {} for m in MODES}
            for i, r in enumerate(raw):
                group[r["ruler"]][r["edition"], r["role"]] = i
            stats = {}

            def checker(rule, key, i, stats=stats, j=j, a=a, b=b, raw=raw, side=side):
                try:
                    v = check(raw[i], a[i], b[i], waiting)
                except Exception:
                    print(label, side, j, i, flush=True)
                    raise
                stats[rule, *key] = v
                for wave in ("all", 1 + j // 286):
                    counts[side, rule, *key, wave].update(v)

            result = choose(group, checker)
            if result["quarantined"]:
                failures[f"{side}-{j}"] = result["quarantined"]
                continue
            for mode in MODES:
                for book in ("XMM", "MM"):
                    for k in (
                        "entered",
                        "no-active",
                        "expiredChief",
                        "proofPossible",
                        "mobileGroup",
                        "whole-dead",
                    ):
                        pair = "".join(
                            str(int(stats[mode, book, role][k] > 0))
                            for role in ("Cleric", "Ref")
                        )
                        paired[side, mode, book, k][pair] += 1
        mark = read(home / label / side / "ready.json")
        require(
            digest(start) == old["observed"][side + "-" + earlier]
            and digest(observed) == mark["proof"]
            and mark["predecessor"] == digest(old)
            and mark["printed"] == digest(cfg)
            and mark["first"] == lo
            and mark["last"] == hi
            and not mark["eligible"]
            and mark["variant"] == side
            and mark["chamber"]
            == ("request" if earlier == "pools-talk" else "corners"),
            "different input",
        )
        signatures[side] = mark["proof"]
    result = dict(
        eligible=False,
        first=lo,
        last=hi,
        observed=signatures,
        prior=digest(old),
        route=earlier,
        guarded=waiting,
        mapProof=digest(lair()),
        primary="alternating" if failures else "square",
        quarantined=failures,
        summary=[[*k, v] for k, v in counts.items()],
        pairs=[[*k, v] for k, v in paired.items()],
    )
    for k, c in counts.items():
        if k[0:3] == ("ranged", "square", "XMM") and k[-1] == "all":
            print(label, k[3], c)
    with (home / (label + ".json")).open("xb") as f:
        f.write(encode(result))
    print(digest(result), flush=True)
    return result


if __name__ == "__main__":
    name, prior, watch = sys.argv[1:4]
    require(
        prior in ("pools-standard", "pools-late", "pools-talk", "pools-far")
        and name.isidentifier()
        and watch in ("yes", "no"),
        "route",
    )
    survey(name, prior, watch == "yes", *map(int, sys.argv[4:]))
