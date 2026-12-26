"""Audit a single road policy change and measure it against the same independent reference."""

from collections import Counter, defaultdict

from . import return_reserve as reserve
from . import return_summary as stats
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest

records = reserve.review
day = records.day
summary = stats.old
panels = stats.panels("fresh")


def address(q):
    return q["seed"], q["grid"], q["holdMissile"]


def first(x, road):
    q = x["q"]
    require(
        road["won"] == bool(x["road"]["finished"] and not x["road"].get("lost")),
        "changed ambush",
    )
    before = next((a for a in x["marks"] if a["label"] == "before-choice"), None)
    when = before["at"] if before else x.get("loss", {}).get("hit", x["cut"])
    traces = Counter(e[2] for e in x["cost"] if e[1] == "wizard" and e[0] <= when)
    role = q.get("driver") or (q["route"] if road["won"] else "lost")
    require(
        q["holdMissile"] is not True or not traces["Magic Missile"],
        "ignored slot strategy",
    )
    log = road.get("economy", [])
    require(log == x.get("economy", []), "different decision events")
    if q["holdMissile"] == "last":
        require(
            all(
                0 < e["charges"] <= 2
                and 1 <= e["ready"] <= 4
                and 1 <= e["threats"] <= 4
                and e["at"] <= when
                and e["waitForDanger"]
                == (e["charges"] == 1 and e["ready"] == 4 and e["threats"] <= 2)
                for e in log
            ),
            "wrong last slot",
        )
        for t in log:
            attacks = [
                (name, rank)
                for when0, who, name, rank in x["cost"]
                if who == "wizard"
                and when0 == t["at"]
                and name in ("Ray of Frost", "Magic Missile")
            ]
            # Holding the last slot does not extend the cantrip's 60-foot range.
            expected = [] if t["range"] > 60 else [("Ray of Frost", 0)]
            if not t["waitForDanger"]:
                expected = [("Magic Missile", 1)]
            require(attacks == expected, "unpaid or out-of-range attack")
    if road["won"]:
        require(
            before
            and all(
                a[0] == b["hp"] and a[3] == b["slots"]
                for a, b in zip(
                    before["body"],
                    road["pre" if q["route"] == "deliver" else "rested"]["members"],
                    strict=True,
                )
            ),
            "different decision inventory",
        )
    return {
        "role": role,
        "held": sum(t["waitForDanger"] for t in log),
        "decisions": len(log),
        "far": sum(t["waitForDanger"] and t["range"] > 60 for t in log),
        "won": int(road["won"]),
        "wounds": sum(c["max"] - c["hp"] for c in road["pre"]["members"])
        if road["won"]
        else "",
        "beforeRest": road["pre"]["members"][0]["slots"][0] if road["won"] else "",
        "missiles": traces["Magic Missile"],
        "shield": traces["Shield"],
        "ray": traces["Ray of Frost"],
        "standing": sum(a["able"] for a in road["pre"]["members"])
        if road["won"]
        else 0,
        "slots": before["body"][0][3][0] if before else 0,
        "probe": digest(road),
    }


def read(home, work, guard, meta, adaptive=False):
    name = "adaptive" if adaptive else "reserve"
    out = work / name
    codes = reserve.bind(home, work, out, guard, adaptive)
    meta[name] = codes

    def fetch(k, requests):
        if not requests:
            return []
        label = name + "/" + k
        group = records.inspect(out, out, label, codes[k], requests, meta)
        if k == "road":
            meta["probes"][label] = meta["blocks"].pop(label)
        else:
            records.geometry(meta, label, out, codes[k], group)
        return group

    probes = fetch("road", reserve.starts(adaptive))
    ordinary = load(work / "starts", "full")
    check = {
        (x["q"]["seed"], x["q"]["grid"]): x for x in ordinary if x["q"]["level"] == 1
    }
    for x in probes:
        q = x["q"]
        if q["holdMissile"]:
            continue
        y = check[q["seed"], q["grid"]]
        require(x == dict(y, q=dict(y["q"], holdMissile=False)), "moved probe")
    data = fetch("day", reserve.decisions(home, probes))
    alternates = {
        k: fetch(k, requests) for k, requests in reserve.branches(data).items()
    }
    origins = {address(x["q"]): x for x in data}
    groups = {k: [x] for k, x in origins.items()}
    for k in ("first", "next", "loss"):
        for y in alternates[k]:
            box = groups[address(y["q"])]
            if k == "loss":
                box[0] = y
            else:
                records.evidence.exact_join(box[0], y)
                require(y.get("first") == box[0].get("first"), "changed first contact")
                box.append(y)
    leaves = []
    for x in probes:
        box = groups[address(x["q"])]
        for y in box:
            records.check.audit(y, origins[address(x["q"])] if y.get("loss") else y)
            strategy = (
                "adaptive" if adaptive else "hold" if x["q"]["holdMissile"] else "spend"
            )
            row = records.facts(y, "aid-main", "fresh", strategy, None, None)
            leaves.append(row | first(y, x))
    return leaves


def compare(leaves, cells):
    field = defaultdict(dict)
    for a in leaves:
        index = (int(a["seed"]), a["grid"], a["method"])
        require(int(a["face"]) not in field[index], "duplicate road replay")
        field[index][int(a["face"])] = a
    out = []
    detail = []
    for mode in stats.start.MODES:
        values = {}
        for seed in panels["all"]:
            full = cells["standard", ("fresh", 1, mode, "full", seed)]
            ref = cells["standard", ("fresh", 1, mode, "ref", seed)]
            pairs = []
            for policy in ("spend", "hold"):
                a = field.pop((seed, mode, policy))
                summary.domains(a)
                if policy == "spend":
                    require(
                        set(a) == set(full)
                        and all(
                            all(
                                str(x[k]) == str(full[i][k])
                                for k in (
                                    "arm",
                                    "driver",
                                    "face",
                                    "life",
                                    "cargo",
                                    "hostage",
                                    "cut",
                                    "stop",
                                    "signedAt",
                                    "second",
                                )
                            )
                            for i, x in a.items()
                        ),
                        "ordinary branch did not reproduce",
                    )
                role = next(iter(a.values()))
                require(
                    all(
                        all(
                            x[k] == role[k]
                            for k in (
                                "won",
                                "role",
                                "missiles",
                                "shield",
                                "ray",
                                "slots",
                                "probe",
                            )
                        )
                        for x in a.values()
                    ),
                    "later intervention changed start",
                )
                own = stats.per_opening(a)
                pairs.append(
                    {
                        "road": int(role["won"]),
                        "wounds": int(role["wounds"]) if int(role["won"]) else "",
                        "beforeRest": int(role["beforeRest"])
                        if int(role["won"])
                        else "",
                        "deferred": int(int(role["held"]) > 0),
                        "role": role["role"],
                        "missiles": int(role["missiles"]),
                        "ray": int(role["ray"]),
                        "shield": int(role["shield"]),
                        "slots": int(role["slots"]),
                        **{
                            k: own[k]
                            for k in (
                                "cargo",
                                "hostage",
                                "score",
                                "dead",
                                "village",
                                "unknown",
                            )
                        },
                    }
                )
            before, after = pairs
            base = stats.per_opening(ref)["score"]
            values[seed] = before, after, base
            detail.append(
                {
                    "grid": mode,
                    "seed": seed,
                    "ref": base,
                    "change": after["score"] - before["score"],
                    "kept": int(before["road"] and after["road"]),
                    **{
                        p + "_" + k: u
                        for p, v in zip(("spend", "hold"), pairs, strict=True)
                        for k, u in v.items()
                    },
                }
            )
        for panel, ids in panels.items():
            n = len(ids)
            previous = Counter()
            changed = Counter()
            stats0 = Counter()
            for s in ids:
                before, after, base = values[s]
                for o, d in ((previous, before), (changed, after)):
                    o.update({k: v for k, v in d.items() if k != "role" and v != ""})
                stats0["ref"] += base
                both = before["road"] and after["road"]
                stats0["sameVictory"] += both
                if both:
                    for k in (
                        "wounds",
                        "slots",
                        "beforeRest",
                        "cargo",
                        "hostage",
                        "village",
                        "dead",
                    ):
                        stats0["paired_" + k] += after[k] - before[k]
                stats0["changeDuty"] += int(both and before["role"] != after["role"])
                stats0["newLoss"] += int(before["road"] > after["road"])
                stats0["newWin"] += int(before["road"] < after["road"])
                delta = after["score"] - before["score"]
                stats0["bothPoints" if both else "otherPoints"] += delta
            delta = changed["score"] - previous["score"]
            require(
                stats0["bothPoints"] + stats0["otherPoints"] == delta, "wrong division"
            )
            out.append(
                {
                    "grid": mode,
                    "panel": panel,
                    "n": n,
                    "reference": stats0["ref"] / n,
                    "spendGap": (previous["score"] - stats0["ref"]) / n,
                    "holdGap": (changed["score"] - stats0["ref"]) / n,
                    "delta": delta / n,
                    "pairedChange": stats0["bothPoints"] / n,
                    **{k: v for k, v in stats0.items() if k.startswith("paired_")},
                    "otherChange": stats0["otherPoints"] / n,
                    **{
                        k: stats0[k]
                        for k in ("sameVictory", "changeDuty", "newLoss", "newWin")
                    },
                    **{
                        p + "_" + k: u
                        for p, v in (("spend", previous), ("hold", changed))
                        for k, u in v.items()
                    },
                }
            )
    require(not field, "foreign seeds")
    return {"strategy": out, "strategy_pairs": detail}


def results(leaves, cells):
    initial = compare([x for x in leaves if x["method"] != "adaptive"], cells)
    alternative = compare(
        [
            dict(x, method="hold") if x["method"] == "adaptive" else x
            for x in leaves
            if x["method"] != "hold"
        ],
        cells,
    )
    return {
        k: [
            dict(row, alternative=label)
            for label, group in (("hold", initial), ("adaptive", alternative))
            for row in group[k]
        ]
        for k in initial
    }
