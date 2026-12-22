"""Reduce conditional receipts to one paired contrast per real road opening."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import branch_tables as old
from . import return_records as audit
from .chain_catalog import require
from .margin_review import LABELS, classify

design = old.scoring.Design((old.EXACT,))
follow = audit.follow
start = audit.start
ARM = ("origin", "ridge", "standard", "base", "offer")
COMPARE = {
    "ridge": "origin",
    "standard": "ridge",
    "base": "standard",
    "offer": "standard",
}
FULL = ("west", "second", "more", "loss", "appointments")
SENSITIVITY = follow.EXPLORE
KEYS = (
    *old.STAT,
    "eliminated",
    "second",
    "granted",
    "westClear",
    "cover",
    "hauls",
    "shuttles",
    "helpers",
    "falls",
    "hit",
    "gear",
    "delayed",
    "atRisk",
    "selfSafe",
    "othersSafe",
    "selfDead",
    "othersDead",
    "allDead",
    "openBoth",
    "aloneCount",
    "readmit",
    "score",
)


def key(x):
    return x["source"], int(x["level"]), x["grid"], x["side"], int(x["seed"])


def trials(source):
    return start.starts() if source == "fresh" else start.old.seeds(0, start.old.END)


def panels(source):
    ids = trials(source)
    return {
        "all": ids,
        "A": [s for i, s in enumerate(ids) if i % 4 < 2],
        "B": [s for i, s in enumerate(ids) if i % 4 >= 2],
    }


def roots(rows, partial=False):
    # Re-entry triggers a *new* exact roll only on first visits lacking one.
    # Fail closed if the two ever coincide: that would need two nested nodes.
    first = {}
    replacements = defaultdict(dict)
    additions = defaultdict(list)
    probes = defaultdict(dict)
    for x in rows:
        k = x["method"]
        parent = x["origin"]
        if k == "origin":
            require(parent == x["receipt"] and parent not in first, "repeated base")
            first[parent] = x
        elif k == "more":
            require(
                int(x["second"]) and int(x["forced"]) and not int(x["oldFace"]),
                "unexpected nested trigger",
            )
            additions[parent].append(x)
        elif k in FULL:
            require(parent not in replacements["main"], "competing endings")
            replacements["main"][parent] = x
        else:
            require(k in (*follow.POLICIES, *SENSITIVITY), "unknown intervention")
            idx = x["parent"]
            require(idx not in probes[k], "duplicate follow-up")
            probes[k][idx] = x
    require(
        set(replacements["main"]) <= set(first)
        and set(additions) <= set(replacements["main"]),
        "orphan",
    )
    cells = defaultdict(dict)
    used = set()

    def add(name, x, parent):
        require(
            key(x) == key(parent)
            and x["arm"] == parent["arm"]
            and x["driver"] == parent["driver"],
            "changed opening",
        )
        group = cells[name, key(x)]
        j = int(x["face"])
        require(j not in group, "duplicate face")
        group[j] = x

    def overlay(x, t):
        v = probes[t].get(x["receipt"])
        if v is None:
            return x
        used.add((t, x["receipt"]))
        require(
            x["face"] == v["face"] and v["origin"] == x["origin"],
            "changed investigation",
        )
        return v

    for receipt, x in first.items():
        add("origin", x, x)
        y = replacements["main"].get(receipt, x)
        initial = y if y["method"] == "west" else x
        add("ridge", overlay(initial, "shelter"), x)
        for row in [y, *additions[receipt]]:
            z = overlay(row, "shelter")
            add("standard", z, x)
            for n in ("base", "offer"):
                add(n, overlay(z, n), x)
        if x["source"] == "old" and int(x["seed"]) in PILOT and not partial:
            add("sample", initial, x)
            for n in SENSITIVITY:
                z = overlay(x, n)
                require((z is not x) == bool(int(x["west"])), "unpaired H4")
                add(n, z, x)
    require(used == {(t, k) for t, c in probes.items() for k in c}, "dangling control")
    for g in cells.values():
        old.domains(g)
        require(len({int(x["second"]) for x in g.values()}) == 1, "mixed visit")
    return dict(cells)


PILOT = tuple(start.old.seeds(0, follow.PROBE))


def group(x):
    stop = x["stop"]
    if stop == "delivered":
        return "delivered"
    if stop == "road-not-cleared":
        return "robbery"
    if x["life"] == "DDDD":
        return "all-dead"
    if stop in ("no-response", "declined", "no-counterparty", "no-capture"):
        return "H6"
    if stop == "cave-open":
        return "H8"
    if stop in ("separated", "down", "retry-contact", "post-limit", "witness-open"):
        return "H2"
    if stop in (
        "returned-after-contact",
        "returned-without-hostage",
        "returned-from-base",
        "returned-after-loss",
    ):
        return "turned"
    if "west" in stop:
        return "H4"
    return "shaft"


def values(x):
    row = old.facts(x)
    life = x["life"]
    for k in (
        "eliminated",
        "second",
        "granted",
        "westClear",
        "cover",
        "hauls",
        "shuttles",
        "helpers",
        "falls",
        "hit",
        "gear",
        "delayed",
    ):
        row[k] = int(x[k])
    row.update(
        selfSafe=int(life[0] == "V"),
        othersSafe=life[1:].count("V"),
        selfDead=int(life[0] == "D"),
        othersDead=life[1:].count("D"),
        allDead=int(life == "DDDD"),
        aloneCount=int(bool(x["alone"])),
        atRisk=int(int(x["present"]) == 0 and life != "DDDD"),
        readmit=int(bool(int(x["second"]) and int(x["hostage"]))),
        openBoth=75 * row["openCargo"] + 25 * row["openHostage"],
        score=75 * row["cargo"] + 25 * row["hostage"],
    )
    require(set(row) == set(KEYS), "unexpected metric")
    return row


def per_opening(t):
    total = Counter()
    for x in t.values():
        total.update(values(x))
    return {k: F(v, len(t)) for k, v in total.items()}


def detail(cells, src, lv, mode, policy, ids):
    what = (src, lv, mode)

    def row(side, s):
        return cells[policy, (*what, side, s)]

    pairs = [
        old.scoring.Pair(s, *(old.by_face(row(side, s)) for side in start.SIDES))
        for s in ids
    ]
    paired = old.scoring.cohort(design, ids, pairs)
    result = []
    for a in paired:
        t = [per_opening(row(side, a.seed)) for side in start.SIDES]
        require(
            t[0]["score"] - t[1]["score"] == a.confirmed * 100, "wrong branch weights"
        )
        result.append((a, *t))
    return result


def arm_stats(scope, records, source, stage):
    n = len(records)
    t = (
        old.precision.check([r[0] for r in records])
        if stage in ("standard", "origin") and scope == "all"
        else {}
    )
    totals = []
    for i in (1, 2):
        s = Counter()
        for r in records:
            s.update(r[i])
        require(s["village"] + s["dead"] + s["unknown"] == 4 * n, "lost survivor")
        totals.append(s)
    f, r = totals
    gap = (f["score"] - r["score"]) / n
    return {
        "n": n,
        "fullMean": f["score"] / n,
        "refMean": r["score"] / n,
        "gap": gap,
        "cargoGap": 75 * (f["cargo"] - r["cargo"]) / n,
        "guideGap": 25 * (f["hostage"] - r["hostage"]) / n,
        "low": sum(a.low * 100 for a, _, _ in records) / n,
        "high": sum(a.high * 100 for a, _, _ in records) / n,
        "flagLow": gap - r["openBoth"] / n,
        "flagHigh": gap + f["openBoth"] / n,
        **{
            k: t.get(k, "")
            for k in ("se", "observedLow", "observedHigh", "csLow", "csHigh")
        },
        **{
            side + "_" + k: s[k]
            for side, s in zip(start.SIDES, totals, strict=True)
            for k in KEYS
        },
    }


def report(rows, partial=False):
    cells = roots(rows, partial)
    results = []
    roads = []
    opened = []
    changes = []
    pending = []
    histories = defaultdict(Counter)
    for src, level, mode in product(audit.SCOPE, start.LEVELS, start.MODES):
        params = {"source": src, "level": level, "grid": mode}
        stages = list(ARM)
        panels0 = panels(src)
        if src == "old" and not partial:
            stages.extend(("sample", *SENSITIVITY))
        totals = {}
        for stage in stages:
            ids = trials(src) if stage in ARM else PILOT
            items = detail(cells, src, level, mode, stage, ids)
            scopes = panels0 if stage in ARM else {"pilot": ids}
            for block, members in scopes.items():
                s = set(members)
                part = [r for r in items if r[0].seed in s]
                t = arm_stats(block, part, src, stage)
                totals[stage, block] = t
                results.append(params | {"method": stage, "panel": block} | t)
                before = COMPARE.get(stage, "sample" if stage in SENSITIVITY else None)
                if not before:
                    continue
                a = totals[before, block]
                own = t["fullMean"] - a["fullMean"]
                ref = t["refMean"] - a["refMean"]
                label = classify((own, own), (ref, ref))
                if block != "all":
                    histories[stage][label] += 1
                changes.append(
                    params
                    | {
                        "panel": block,
                        "before": before,
                        "after": stage,
                        "own": own,
                        "ref": ref,
                        "delta": own - ref,
                        "label": label,
                        **{
                            k: t[k] - a[k]
                            for k in (
                                "full_cargo",
                                "ref_cargo",
                                "full_hostage",
                                "ref_hostage",
                                "full_village",
                                "ref_village",
                                "full_dead",
                                "ref_dead",
                            )
                        },
                    }
                )
            if stage != "standard":
                continue
            cuts = defaultdict(Counter)
            for a, f, r in items:
                place = (
                    ("both-fail" if r["lost"] else "full-fail")
                    if f["lost"]
                    else ("ref-fail" if r["lost"] else "both-win")
                )
                line = cuts[place]
                line["n"] += 1
                for side, d in (("full", f), ("ref", r)):
                    line[side + "_cargo"] += d["cargo"]
                    line[side + "_guide"] += d["hostage"]
                    for name in (
                        "village",
                        "dead",
                        "unknown",
                        "selfSafe",
                        "othersSafe",
                    ):
                        line[side + "_" + name] += d[name]
                line["points"] += 100 * a.confirmed
                opened.append(
                    params
                    | {
                        "seed": a.seed,
                        "road": place,
                        "gap": a.confirmed * 100,
                        "low": a.low * 100,
                        "high": a.high * 100,
                        **{
                            side + "_" + k: o[k]
                            for side, o in (("full", f), ("ref", r))
                            for k in (
                                "score",
                                "cargo",
                                "hostage",
                                "village",
                                "dead",
                                "unknown",
                            )
                        },
                    }
                )
            require(
                sum(d["n"] for d in cuts.values()) == len(ids)
                and sum(d["points"] for d in cuts.values()) / len(ids)
                == totals["standard", "all"]["gap"],
                "road accounting",
            )
            for k, d in sorted(cuts.items()):
                roads.append(
                    params
                    | {
                        "road": k,
                        **d,
                        "share": d["points"] / len(ids),
                        "conditional": d["points"] / d["n"],
                    }
                )
            for side in start.SIDES:
                counts = defaultdict(Counter)
                for seed in ids:
                    bucket = cells[stage, (src, level, mode, side, seed)]
                    for x in bucket.values():
                        rec = counts[group(x), x["stop"]]
                        w = F(1, len(bucket))
                        rec["mass"] += w
                        for k, d in values(x).items():
                            rec[k] += w * d
                        rec["guideRoom"] += (
                            25 * w * (not int(x["hostage"]) and not int(x["guideDead"]))
                        )
                        rec["cargoRoom"] += 75 * w * (not int(x["cargo"]))
                require(
                    sum(q["mass"] for q in counts.values()) == len(ids),
                    "unassigned branch",
                )
                for (kind, stop), v in sorted(counts.items()):
                    pending.append(
                        params
                        | {
                            "side": side,
                            "kind": kind,
                            "stop": stop,
                            **v,
                            "wide": (v["guideRoom"] + v["cargoRoom"]) / len(ids),
                            "flagged": v["openBoth"] / len(ids),
                        }
                    )
    history = audit.earlier.read_table(audit.earlier.PUBLIC / "history.csv")
    for label, c in sorted(histories.items()):
        history.append(
            {
                "scope": "follow-" + label,
                "n": sum(c.values()),
                **{k: c[k] for k in LABELS},
            }
        )
    return {
        "summary": results,
        "roads": roads,
        "paired": opened,
        "pending": pending,
        "changes": changes,
        "history": history,
    }
