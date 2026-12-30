"""Each departure and each role has exactly its original share.
Only future draws branch. The 12 response policies never share a denominator.
"""

from collections import Counter, defaultdict
from fractions import Fraction as F

from strength.adventure import captive_report, junction_revisit
from strength.adventure import mouth_report as parent
from strength.adventure.chain_catalog import require
from strength.adventure.margin_review import LABELS, classify

from . import den_reentry_runs as runs

COST = (
    "cargo",
    "hostage",
    "openHostage",
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "othersSafe",
    "score",
)
DETAIL = (
    "seen",
    "struck",
    "eye",
    "guard",
    "met",
    "request",
    "west",
    "flood",
    "fall",
    "pools",
    "summit",
    "stopped",
    "repelled",
    "found",
    "killed",
    "escaped",
    "evidence",
    "presented",
    "ransom",
    "released",
    "slots",
    "kit",
    "arrows",
)
SEATS = ("full", "ref")
PANELS = ("A", "B", "all")


def schema():
    return {
        (mode, arm): (8 if mode in runs.SHARED and arm in runs.REPEAT else 1)
        for mode in parent.tables.ledger.run.CORE
        for arm in (runs.CASES if mode == "listen" else ("confirm",))
    }


def lookup(records):
    reference = {
        (r["leaf"], r["mode"]): r
        for r in captive_report.data(junction_revisit.PUBLIC / "routes.csv.gz")
        if int(r["window"])
    }
    require(
        len(reference) == 556
        and all(r["life"] == "VVVV" and r["face"] == "0" for r in reference.values()),
        "extend the d4 overlay before use",
    )
    table = defaultdict(dict)
    for t in records:
        key = t["leaf"], t["mode"]
        expected = reference[key]
        require(
            all(
                str(t[k]) == expected[k]
                for k in ("grid", "level", "side", "seed", "face")
            ),
            "changed identity",
        )
        which = t["trial"] + "-" + str(t["copy"])
        require(which not in table[key], "double weight")
        table[key][which] = t
    require(reference.keys() == table.keys(), "lost activation")
    active = {}
    for (leaf, m), groups in table.items():
        require(runs.roster(m).keys() == groups.keys(), "different repeats")
        x = reference[leaf, m]
        who = m, x["level"], x["grid"], x["seed"], x["side"]
        require(who not in active, "duplicate road")
        active[who] = groups
    return active


def check_crew(v):
    require(
        v["selfSafe"] + v["othersSafe"] == v["safe"]
        and v["safe"] + v["dead"] + v["unknown"] == 4
        and v["score"] == 75 * v["cargo"] + 25 * v["hostage"]
        and v["hostage"] + v["openHostage"] <= 1,
        "broken party or unearned score",
    )


def overlay(q, data, side, arm, n):
    base = Counter({k: F(q[side + "_" + k]) for k in COST})
    check_crew(base)
    if data is None or arm == "home":
        return base
    require(
        base["cargo"] == base["openHostage"] == 1
        and not base["hostage"]
        and base["safe"] == 4,
        "wrong control to replace",
    )
    v = Counter()
    for i in range(1, n + 1):
        t = data[arm + "-" + str(i)]
        for k in (*COST[:-1], *DETAIL):
            v[k] += int(t[k])
        v["score"] += 75 + 25 * int(t["hostage"])
    z = Counter({k: F(h, n) for k, h in v.items()})
    z["activated"] = 1
    check_crew(z)
    return z


def write_numbers(v, keys):
    return {k: v[k] for k in keys}


def effects(rows):
    tables = lookup(rows)
    manifest = schema()
    modes = sorted({k for k, _ in manifest})
    sums = defaultdict(Counter)
    pairs = []
    changed = defaultdict(list)
    used = set()
    for q in parent.rows("paired"):
        m = q["mode"]
        if m not in modes or q["batch"] != "main":
            continue
        l, g, seed = q["level"], q["grid"], q["seed"]
        prefixes = [(m, l, g, seed, s) for s in SEATS]
        used.update(k for k in prefixes if k in tables)
        # Variants with one observation also retain a one-draw reference.
        tests = [
            (arm, n)
            for (mode, arm), times in manifest.items()
            if mode == m
            for n in ((1, 2, 4, 8) if times == 8 else (1,))
        ]
        ref = [overlay(q, None, s, "home", 1) for s in SEATS]
        for arm, n in tests:
            result = [
                overlay(q, tables.get(k), s, arm, n)
                for s, k in zip(SEATS, prefixes, strict=True)
            ]
            dx, dy = [
                end["score"] - begin["score"]
                for end, begin in zip(result, ref, strict=True)
            ]
            for p in (q["part"], "all"):
                for pos, s in enumerate(SEATS):
                    b = sums[m, l, g, p, s, arm, n]
                    b.update(result[pos])
                    b["n"] += 1
                    for k in COST:
                        b["base" + k] += ref[pos][k]
                changed[m, l, g, p, arm, n].append(dx - dy)
            if any(k in tables for k in prefixes) and n in (1, 8):
                pairs.append(
                    {
                        "mode": m,
                        "level": l,
                        "grid": g,
                        "part": q["part"],
                        "seed": seed,
                        "trial": arm,
                        "repeat": n,
                        "team": dx,
                        "sub": dy,
                        "delta": dx - dy,
                        **{
                            s + "_" + k: z[k]
                            for s, z in zip(SEATS, result, strict=True)
                            for k in (
                                "activated",
                                "hostage",
                                "openHostage",
                                "safe",
                                "dead",
                                "unknown",
                                "selfSafe",
                                "othersSafe",
                            )
                        },
                    }
                )
    require(used == tables.keys(), "orphaned route")
    totals = []
    for (m, l, g, p, s, a, n), c in sorted(sums.items()):
        count = 512 if p == "all" else 256
        require(
            c["n"] == count
            and c["safe"] + c["unknown"] + c["dead"] == 4 * count
            and c["cargo"] == c["basecargo"],
            "lost denominator",
        )
        totals.append(
            {
                "mode": m,
                "level": l,
                "grid": g,
                "part": p,
                "side": s,
                "trial": a,
                "repeat": n,
                "n": count,
                "before": c["basescore"] / count,
                "after": c["score"] / count,
                **write_numbers(c, ("activated", *COST, *DETAIL)),
                **{"d" + k: c[k] - c["base" + k] for k in COST},
            }
        )
    diffs = []
    for (m, l, g, p, a, n), changes in sorted(changed.items()):
        full, ref = [sums[m, l, g, p, s, a, n] for s in SEATS]
        count = full["n"]
        change = sum(changes) / count
        dx, dy = [(v["score"] - v["basescore"]) / count for v in (full, ref)]
        require(len(changes) == count and change == dx - dy, "mismatched starts")
        base = (full["basescore"] - ref["basescore"]) / count
        diffs.append(
            {
                "mode": m,
                "level": l,
                "grid": g,
                "part": p,
                "trial": a,
                "repeat": n,
                "n": count,
                "team": dx,
                "sub": dy,
                "before": base,
                "after": base + change,
                "delta": change,
                "affected": sum(z != 0 for z in changes),
                "low": (sum(changes) - max(changes)) / (count - 1),
                "high": (sum(changes) - min(changes)) / (count - 1),
                "direction": classify((dx, dx), (dy, dy)),
                **{
                    s + "_" + k: v[k] - v["base" + k]
                    for s, v in zip(SEATS, (full, ref), strict=True)
                    for k in (
                        "hostage",
                        "safe",
                        "dead",
                        "unknown",
                        "selfSafe",
                        "othersSafe",
                    )
                },
            }
        )
    return totals, diffs, pairs


def twins(rows):
    # Did the same adventurers achieve the result, or did totals mask
    # different recipients? Use matched draws at the fork, not ratios.
    grouped = defaultdict(dict)
    for t in rows:
        if t["mode"] != "listen":
            continue
        by = grouped[t["leaf"], int(t["copy"])]
        require(t["trial"] not in by, "repeated comparison")
        by[t["trial"]] = t
    groups = defaultdict(Counter)
    for x in grouped.values():
        for a, b in (
            ("stairs", "press"),
            ("bypass", "confirm"),
            ("ready", "confirm"),
            ("picket", "confirm"),
            ("relay", "confirm"),
            ("tell", "confirm"),
            ("pool", "confirm"),
            ("confirm", "stairs"),
        ):
            if a not in x:
                continue
            f, r = x[a], x[b]
            key = str(f["level"]), f["grid"], f["side"], a, b
            c = groups[key]
            c["n"] += 1
            left, right = int(f["hostage"]), int(r["hostage"])
            c[
                "both"
                if left and right
                else "first"
                if left
                else "second"
                if right
                else "neither"
            ] += 1
            c["sameLife"] += f["life"] == r["life"]
            c["asked"] += int(f["request"])
            c["different"] += f["assent"] != r["assent"]
            c["turned"] += int(f["stopped"])
            c["reported"] += int(f["guard"])
            for u, v in zip(f["life"], r["life"], strict=True):
                c[(u + v).replace("?", "U")] += 1
            for k in ("dead", "safe", "unknown", "slots", "kit", "arrows"):
                c[k] += int(f[k]) - int(r[k])
    fields = (
        "n",
        "both",
        "first",
        "second",
        "neither",
        "sameLife",
        "asked",
        "different",
        "turned",
        "reported",
        "safe",
        "dead",
        "unknown",
        "slots",
        "kit",
        "arrows",
        "VV",
        "VD",
        "VU",
        "DV",
        "DD",
        "DU",
        "UV",
        "UD",
        "UU",
    )
    return [
        {
            "level": l,
            "grid": g,
            "side": s,
            "firstArm": a,
            "secondArm": b,
            **write_numbers(t, fields),
        }
        for (l, g, s, a, b), t in sorted(groups.items())
    ]


def comparisons(totals):
    index = {
        (
            t["level"],
            t["grid"],
            t["part"],
            t["mode"],
            t["trial"],
            t["side"],
            t["repeat"],
        ): t
        for t in totals
    }
    names = []
    for a, b in (
        ("listen", "noise"),
        ("correct", "react"),
        ("correct", "listen"),
        ("react", "noise"),
    ):
        names.append((a, "confirm", b, "confirm"))
    for a, b in (
        ("stairs", "press"),
        ("bypass", "confirm"),
        ("ready", "confirm"),
        ("confirm", "stairs"),
        ("picket", "confirm"),
    ):
        names.append(("listen", a, "listen", b))
    out = []
    for l in "12":
        for g in ("square", "alternating"):
            for p in PANELS:
                for am, a, bm, b in names:
                    for n in (1, 8):
                        f, r, u, v = [
                            index[l, g, p, m, k, s, n]
                            for m, k in ((am, a), (bm, b))
                            for s in SEATS
                        ]
                        dx = f["after"] - u["after"]
                        dy = r["after"] - v["after"]
                        out.append(
                            {
                                "level": l,
                                "grid": g,
                                "part": p,
                                "repeat": n,
                                "mode": am,
                                "trial": a,
                                "otherMode": bm,
                                "other": b,
                                "team": dx,
                                "sub": dy,
                                "delta": dx - dy,
                                "prior": (f["before"] - r["before"])
                                - (u["before"] - v["before"]),
                                "safeFull": f["safe"] - u["safe"],
                                "safeRef": r["safe"] - v["safe"],
                                "direction": classify((dx, dx), (dy, dy)),
                            }
                        )
    return out


def frontier(totals):
    # Only selectable routes in a single ruling. A refusal to return
    # always keeps the actually verified journey home.
    options = defaultdict(dict)
    for t in totals:
        if (
            t["mode"] != "listen"
            or t["trial"] not in ("confirm", "bypass", "stairs", "press")
            or t["repeat"] != 8
        ):
            continue
        b = options[t["level"], t["grid"], t["part"], t["side"]]
        b["home"] = (0, 0, 0, 0)
        b[t["trial"]] = (t["dhostage"], t["dselfSafe"], t["dothersSafe"], -t["ddead"])
    out = []
    for (l, g, p, s), plans in sorted(options.items()):
        for k, z in plans.items():
            better = sorted(
                name
                for name, o in plans.items()
                if o != z and all(a >= b for a, b in zip(o, z, strict=True))
            )
            out.append(
                {
                    "level": l,
                    "grid": g,
                    "part": p,
                    "side": s,
                    "trial": k,
                    "delivered": z[0],
                    "self": z[1],
                    "others": z[2],
                    "deaths": -z[3],
                    "front": int(not better),
                    "dominatedBy": "+".join(better),
                }
            )
    return out


def short_teams(rows):
    counts = defaultdict(Counter)
    for t in rows:
        q = counts[int(t["departed"]) - 3, t["trial"]]
        q["n"] += 1
        for k in (
            "met",
            "guard",
            "request",
            "hostage",
            "openHostage",
            "safe",
            "dead",
            "unknown",
            "summit",
            "selfSafe",
            "othersSafe",
        ):
            q[k] += int(t[k])
        q["newDead"] += int(t["dead"]) - 1
        q["heard"] += t["report"] in ("eyewitness", "visitor")
        q["hold"] += t["assent"] == "hold"
        q["turnBack"] += t["route"] == "home"
    return [
        {
            "missing": k,
            "trial": a,
            **write_numbers(
                t,
                (
                    "n",
                    "met",
                    "newDead",
                    "guard",
                    "heard",
                    "request",
                    "hold",
                    "turnBack",
                    "summit",
                    "hostage",
                    "openHostage",
                    "safe",
                    "dead",
                    "unknown",
                    "selfSafe",
                    "othersSafe",
                ),
            ),
        }
        for (k, a), t in sorted(counts.items())
    ]


def outputs(rows, small):
    totals, diffs, pairs = effects(rows)
    cross = comparisons(totals)
    history = parent.rows("history")
    groups = defaultdict(Counter)
    for row in diffs + cross:
        if row["part"] == "all" or row["repeat"] != schema()[row["mode"], row["trial"]]:
            continue
        title = "/".join(
            (
                "fork",
                row["mode"],
                row["trial"],
                row.get("otherMode", row["mode"]),
                row.get("other", "home"),
            )
        )
        groups[title][row["direction"]] += 1
    history.extend(
        {"scope": k, "n": sum(c.values()), **write_numbers(c, LABELS)}
        for k, c in sorted(groups.items())
    )
    return {
        "totals": totals,
        "changes": diffs,
        "pairs": pairs,
        "versus": cross,
        "matched": twins(rows),
        "frontier": frontier(totals),
        "smaller": short_teams(small),
        "history": history,
    }
