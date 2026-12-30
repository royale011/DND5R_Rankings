"""Recalculate the two reports and the physical ledger. No hostage credit."""

import gzip
import json
from collections import Counter, defaultdict
from functools import cache
from math import ceil

from strength.adventure.grid_policy import MODES, choose, consistent

from den_bridge import bridge
from den_check import span, stage
from den_rays import paths
from west_care_check import people
from west_check import digest, encode, home, packet, read, require, roll, source, stamp


@cache
def map7():
    return bridge()


def observe(raw, before, v, control="standard", absent=()):
    c = Counter(starts=1)
    require(
        v["key"] == before["key"] and v["from"] == stamp(before) and not v["eligible"],
        "different expedition",
    )
    if before["reason"] != "provisioned":
        require(
            v["reason"] == "before-bridge" and not v.get("action"), "invented sight"
        )
        c["earlier"] += 1
        return c
    require(
        v["entered"] == before["now"]
        and v["light"] == before["depart"]
        and v["forewarned"] == before["sent"],
        "reset officer",
    )
    initial = before["wing"]
    rule = raw["ruler"]
    sheets = people(raw)
    table = map7()
    if v["reason"] == "expired-on-approach":
        require(
            "action" not in v
            and (v["until"] >= 259200 or v["until"] >= v["light"]["until"]),
            "premature end",
        )
        c["expired"] += 1
        return c
    s = v["scene"]
    b = v["action"]
    courier = "pool-b" if control in ("far", "both") else "courier"
    require(
        s.get("emissary", "courier") == courier
        and s.get("awaitClash", False) == (control in ("late", "both")),
        "mixed relay",
    )
    require(
        s["key"] == v["key"]
        and s["source"] == v["light"]
        and s["now"] < min(s["source"]["until"], 259200)
        and s["arrival"] == raw["arrival"]
        and s["seed"] == roll(raw["seed"], 1073741823, "1A-bridge-pools", 1),
        "lost clock",
    )
    mobile = {w["id"]: w for w in s["line"]}
    require(
        len(mobile) == len(before["line"]) == len(v["fronts"]) == 4, "missing traveler"
    )
    for w in before["after"]:
        other = mobile[w["id"]]
        require(
            all(
                other[q] == w[q]
                for q in (
                    "job",
                    "hp",
                    "slots",
                    "ammo",
                    "hd",
                    "gear",
                    "lay",
                    "wind",
                    "rages",
                )
            ),
            "free recharge",
        )
    wards = {q["id"]: q for q in s["roster"]}
    require(
        set(wards)
        == (set(table["ranks"]) - set(absent))
        | ({"bridge"} if initial["watch"] else set()),
        "unknown garrison",
    )
    if initial["watch"]:
        require(
            wards["bridge"]["point"] == table["sentry"]
            and wards["bridge"]["hp"] == initial["watch"],
            "healed sentry",
        )
        c["bridge"] += 1
    for k, p in table["ranks"].items():
        if k in absent:
            continue
        actor = wards[k]
        require(
            actor["point"] == p
            and actor["hp"]
            == (
                11
                if k.startswith("pool-wolf")
                else 10
                if raw["edition"] == "XMM"
                else 7
            ),
            "different defenders",
        )
    idx = s["first"]["step"]
    require(3 <= idx < len(table["lane"]), "not in the corridor")
    n = 0
    for i, x in enumerate(v["fronts"]):
        k = x["by"]
        consistent(
            k == before["line"][i]
            and x["speed"] == sheets[k]["profile"]["speed"]
            and mobile[k]["point"] == x["path"][-1]
            and x["path"]
            == [[6 + m, 5, 0] for m in range(i, 0, -1)] + table["lane"][: idx - i + 1],
            "false deployment",
        )
        steps = phase = 0
        for a, p in zip(x["path"], x["path"][1:]):
            consistent(span(a, p, "square") == 5, "unpaid corner")
            steps += span(a, p, rule, phase)
            phase += int(a[0] != p[0] and a[1] != p[1])
        consistent(
            steps == x["feet"] and x["seconds"] == 6 * ceil(steps / x["speed"]),
            "invented travel time",
        )
        n = max(n, x["seconds"])
    require(s["now"] == before["now"] + n, "wrong first exposure")
    for i in range(idx + 1):
        found = []
        for j, pc in enumerate(before["line"]):
            if j > i:
                continue
            point = table["lane"][i - j]
            for k, t in wards.items():
                length = span(t["point"], point, rule)
                if (
                    t["label"] == "Wolf"
                    and raw["edition"] == "MM"
                    and pc != v["light"]["keeper"]
                ):
                    continue
                if length <= 60 and paths(tuple(t["point"]), tuple(point), "H7"):
                    found.append([pc, k, length])
        consistent(
            found == (s["first"]["seen"] if i == idx else []), "later disclosure"
        )
    require(b["reason"] == v["reason"] and b["at"] == v["until"], "wrong stop")
    effects = stage(raw, s, dict(**s, fight=b), "pools")
    effects.pop("starts")
    c.update(effects)
    runner = b["relay"]["run"]
    c["priorWarning"] += int(v["forewarned"] is not None)
    c["hitCourier"] += int(
        any(t[3] == "enemy-hp" and t[4] == courier for t in b["events"])
    )
    if runner:
        legs = [
            t
            for t in b["events"]
            if t[3] == "run" and t[4] == "courier" and t[2] == courier
        ]
        first = next(t for t in b["events"] if t[3] == "pools-contact")
        c["seenRunning"] += int(bool(legs[0][-1]))
        c["singleTurn"] += int(len(legs) == 1)
        c["startedFlight"] += int(first[2] == courier)
        c["withinRound"] += int(first[0] == legs[0][0])
        c["feet" + str(sum(t[6] for t in legs))] += 1
    c["delayedAlarm"] += int(runner is not None and b["relay"]["reported"] is None)
    return c


def collect(contrast=False):
    marks = {}
    totals = defaultdict(Counter)
    faults = {}
    pairs = defaultdict(Counter)
    anchor = read(home / "route-inventory.json")
    cases = (
        [("leave-den", "pools-far"), ("leave-den", "pools-late")]
        if contrast
        else [("leave-den", "pools-standard"), ("leave-negotiation", "pools-talk")]
    )
    base = read(home / "pool-crossings.json") if contrast else None
    for side, folder in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        log = defaultdict(list)
        for j in range(572):
            raw = json.loads(
                gzip.decompress((folder / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            group = {mode: {} for mode in MODES}
            for i, x in enumerate(raw):
                group[x["ruler"]][x["edition"], x["role"]] = i
            prior = packet(home, "pools-standard", side, j) if contrast else None
            for old, new in cases:
                one, two = [packet(home, tag, side, j) for tag in (old, new)]
                require(len(one) == len(two) == 8, "outcomes")
                if not log[old] or log[old][-1][0] != j:
                    log[old].append([j, digest(one)])
                if contrast and new == cases[0][1]:
                    log["pools-standard"].append([j, digest(prior)])
                log[new].append([j, digest(two)])
                temporary = {}

                def audit(
                    rule,
                    key,
                    i,
                    side=side,
                    j=j,
                    raw=raw,
                    one=one,
                    two=two,
                    new=new,
                    temporary=temporary,
                    prior=prior,
                ):
                    try:
                        q = observe(raw[i], one[i], two[i], new.split("-")[1])
                        if contrast:
                            x, y = prior[i], two[i]
                            if x.get("scene"):
                                a, b = x["action"], y["action"]
                                require(
                                    x["from"] == y["from"]
                                    and x["scene"]["line"] == y["scene"]["line"]
                                    and x["scene"]["roster"] == y["scene"]["roster"]
                                    and a["init"] == b["init"]
                                    and a["seed"] == b["seed"],
                                    "changed combat",
                                )
                                q["changedReport"] += int(
                                    bool(a["relay"]["reported"])
                                    != bool(b["relay"]["reported"])
                                )
                                q["changedTime"] += int(
                                    a["relay"]["reported"] != b["relay"]["reported"]
                                )
                                q["changedClearance"] += int(
                                    (x["reason"] == "cleared")
                                    != (y["reason"] == "cleared")
                                )
                                q["changedSurvival"] += int(
                                    [w["dead"] for w in a["final"]]
                                    != [w["dead"] for w in b["final"]]
                                )
                            else:
                                require(x == y, "ineligible route carried")
                    except Exception:
                        print(side, j, i, new, flush=True)
                        raise
                    temporary[rule, *key] = q
                    for wave in ("all", j // 286 + 1):
                        totals[side, *key, rule, new, wave].update(q)

                output = choose(group, audit)
                if output["quarantined"]:
                    faults[f"{side}-{j}-{new}"] = output["quarantined"]
                    continue
                for mode in MODES:
                    for book in ("XMM", "MM"):
                        for k in ("cleared", "entered", "allReady", "allAlive", "told"):
                            cell = "".join(
                                str(int(temporary[mode, book, c][k] > 0))
                                for c in ("Cleric", "Ref")
                            )
                            pairs[side, book, mode, new, k][cell] += 1
        for name, rows in log.items():
            f = read(home / name / side / "ready.json")
            key = side + "-" + name
            require(
                digest(rows) == f["proof"]
                and f["last"] == 572
                and f["first"] == 0
                and f["variant"] == side
                and not f["eligible"],
                "different corridor",
            )
            marks[key] = f["proof"]
            if name.startswith("pools"):
                cfg = read(home / name / "sources.json")
                if name == "pools-standard" and contrast:
                    require(base["observed"][key] == marks[key], "new baseline")
                require(
                    f["printed"] == digest(cfg)
                    and cfg.get("emissary", "courier")
                    == ("pool-b" if name == "pools-far" else "courier")
                    and cfg.get("awaitClash", False) == (name == "pools-late")
                    and f["predecessor"] == digest(anchor)
                    and f["chamber"]
                    == ("request" if name == "pools-talk" else "corners")
                    and read(home / name / "sources.json")["bridge"] == map7(),
                    "wrong section",
                )
            else:
                require(anchor["observed"][key] == marks[key], "bad parent")
    for k, v in totals.items():
        if k[1] == "XMM" and k[3] == "square" and k[-1] == "all":
            print(k, v)
    doc = dict(
        eligible=False,
        parent=digest(anchor),
        mapProof=digest(map7()),
        observed=marks,
        primary="alternating" if faults else "square",
        quarantined=faults,
        summary=[[*k, v] for k, v in totals.items()],
        pairs=[[*k, v] for k, v in pairs.items()],
    )
    artifact = "pool-roles.json" if contrast else "pool-crossings.json"
    if contrast:
        doc["other"] = digest(base)
    with (home / artifact).open("xb") as f:
        f.write(encode(doc))
    print(digest(doc))


if __name__ == "__main__":
    import sys

    require(sys.argv[1:] in ([], ["--contrast"]), "unrecognized control")
    collect(bool(sys.argv[1:]))
