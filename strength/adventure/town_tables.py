"""Equal weight per paired road start, regardless of how many return choices are tried."""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import return_report as baseline
from . import return_summary as previous
from . import town_proof as trial
from .chain_catalog import require
from .margin_review import LABELS, classify

old = previous.old
seeds = previous.panels("fresh")
SITES = trial.later.PROFILES + ("shelter", "save")
AMOUNTS = trial.market.BAGS
PARENT = {
    "injured": "prior",
    "overnight": "prior",
    "cautious": "prior",
    "village": "prior",
    "shelter": "village",
    "save": "shelter",
}
METRICS = (
    "cargo",
    "hostage",
    "post",
    "west",
    "westClear",
    "den",
    "unknown",
    "dead",
    "village",
    "selfSafe",
    "othersSafe",
    "selfDead",
    "othersDead",
    "score",
)
EXTRA = (
    "priceCp",
    "debtCp",
    "pause",
    "wizardGain",
    "warlockGain",
    "hpGain",
    "h6Rest",
    "laterGain",
    "h6Slot",
    "priorSlot",
)
SCENES = tuple((s, m) for m in AMOUNTS for s in SITES)


def addr(x):
    return int(x["level"]), x["grid"], int(x["seed"]), x["side"]


def domain(row):
    old.domains(row)
    require(len({(x["method"], x["arm"]) for x in row.values()}) == 1, "mixed arm")
    scores = previous.design.collapse(old.by_face(row))
    require(0 <= scores[0] <= scores[1] <= 1, "invalid upper limit")
    return row


def assemble(rows, choices, updates=(), decisions=()):
    historic = previous.roots(baseline.load_table("records"))
    index = {}
    for x in choices:
        k = addr(x)
        require(k not in index, "duplicate departure")
        index[k] = x
        if not int(x["won"]):
            require(
                all(x[a] == "loss" for a in trial.later.PROFILES),
                "departure after loss",
            )
        elif x["route"] == "deliver":
            require(
                all(x[a] == "direct" for a in trial.later.PROFILES),
                "delayed precondition",
            )
        else:
            require(
                x["prior"] == "earlier"
                and x["village"] == "direct"
                and x["injured"] == ("direct" if int(x["hurt"]) else "earlier")
                and x["overnight"] == ("later" if int(x["night"]) else "earlier")
                and x["cautious"] == ("later" if int(x["risk"]) else "earlier"),
                "decision after the fact",
            )
    revised = bool(updates)
    if revised:
        new = {addr(t): t for t in decisions}
        require(
            len(decisions) == len(new)
            and set(new) == {k for k in index if k[-1] == "ref"},
            "missing reference profile",
        )
        for k, r in new.items():
            old_choice = index[k]
            require(
                all(
                    str(old_choice[field]) == str(r[field])
                    for field in ("won", "location", "guide", "early", "hurt")
                ),
                "different ambush",
            )
            require(
                old_choice["route"] == r["route"] or int(r["triggered"]),
                "changed choice without healing",
            )
            index[k] = r
    need = set(
        product(
            trial.town.start.LEVELS,
            trial.town.start.MODES,
            seeds["all"],
            trial.town.start.SIDES,
        )
    )
    require(need == set(index), "missing or additional starts")
    arms = defaultdict(dict)
    replacements = defaultdict(dict)
    for row in rows:
        name = row["method"]
        if name in trial.SOURCES:
            box = arms[addr(row), name, row["arm"]]
            face = int(row["face"])
            require(face not in box, "duplicate observation")
            box[face] = row
        else:
            require(
                name in (*trial.BENDS.values(), "defer")
                and row["parent"] not in replacements[name],
                "extra rest",
            )
            replacements[name][row["parent"]] = row
    options = {}
    shadows = {}
    replay = defaultdict(dict)
    for row in updates:
        label = row["method"]
        if label in ("fair-bend0", "fair-together"):
            require((label, row["parent"]) not in shadows, "multiple physical receipts")
            shadows[label, row["parent"]] = row
        else:
            require(label in ("fair-later", "early"), "unknown correction")
            face = int(row["face"])
            box = replay[addr(row), label]
            require(face not in box, "duplicate control")
            box[face] = row

    def corrected(original, alternate):
        row = shadows.pop((alternate, original["receipt"]), original)
        require(
            row is original
            or row["method"] == alternate
            and addr(row) == addr(original)
            and row["arm"] == original["arm"]
            and int(row["face"]) == int(original["face"])
            and row["forced"] == original["forced"]
            and int(row["hdSpent"]) > 0,
            "incompatible substitution",
        )
        return row

    for k, start in index.items():
        lv, mode, s, side = k
        original = historic["standard", ("fresh", lv, mode, side, s)]
        ref = revised and side == "ref"
        if ref and int(start["won"]) and start["route"] != "deliver":
            original = domain(replay.pop((k, "early"), {}))
            require(
                all(x["driver"] == start["driver"] for x in original.values()),
                "wrong driver",
            )
        require(
            {x["arm"] for x in original.values()} == {start["route"]}
            if int(start["won"])
            else all(x["stop"] == "road-not-cleared" for x in original.values()),
            "foreign fork",
        )
        options[k, "earlier", ""] = original

        def fetch(name, arm="", k=k):
            return domain(arms.pop((k, name, arm), {}))

        def more(g, stage):
            extended = {}
            for i, orig in g.items():
                row = orig
                if int(orig["west"]):
                    row = replacements[stage].pop(orig["receipt"], None)
                    require(
                        row
                        and addr(row) == addr(orig)
                        and row["arm"] == orig["arm"]
                        and int(row["face"]) == i
                        and int(row["forced"]) == int(orig["forced"]),
                        "missing or mismatched rest",
                    )
                extended[i] = corrected(row, "fair-bend0") if row is not orig else row
            old.domains(extended)
            return extended

        if int(start["won"]):
            direct = fetch("together")
            options[k, "direct", ""] = {
                i: corrected(v, "fair-together") for i, v in direct.items()
            }
            options[k, "shelter", ""] = more(direct, "bend0")
            options[k, "save", ""] = (
                more(direct, "defer") if side == "full" else options[k, "shelter", ""]
            )
            if ref:
                arms.pop((k, "later", ""), None)
                if "later" in (start["overnight"], start["cautious"]):
                    options[k, "later", ""] = domain(replay.pop((k, "fair-later"), {}))
            elif "later" in (start["overnight"], start["cautious"]):
                options[k, "later", ""] = fetch("later")
            if start["route"] == "deliver":
                require(
                    set(original) == set(direct)
                    and all(
                        str(original[i][f]) == str(x[f])
                        for i, x in direct.items()
                        for f in (
                            "cargo",
                            "hostage",
                            "life",
                            "westClear",
                            "stop",
                            "den",
                        )
                    ),
                    "direct control changed",
                )
        else:
            for a in AMOUNTS:
                g = fetch("resupply", a)
                options[k, "loss", a] = g
                options[k, "lossBreak", a] = more(g, "bendAfter")
    require(not shadows and not replay, "incomplete matching")
    require(not arms and not any(replacements.values()), "orphan outcomes")
    return options, index


def choice(start, site, arm):
    require(site in SITES and arm in AMOUNTS, "undeclared comparison")
    if not int(start["won"]):
        return ("lossBreak" if site in ("shelter", "save") else "loss"), arm
    return (site if site in ("shelter", "save") else start[site]), ""


def numbers(group):
    counts = Counter()
    for x in group.values():
        for t in ("cargo", "hostage", "west", "westClear", "post", "den"):
            counts[t] += int(x[t])
        life = x["life"]
        require(len(life) == 4 and set(life) <= set("DV?"), "unresolved seat missing")
        counts.update(
            village=life.count("V"),
            unknown=life.count("?"),
            dead=life.count("D"),
            selfSafe=int(life[0] == "V"),
            othersSafe=life[1:].count("V"),
            selfDead=int(life[0] == "D"),
            othersDead=life[1:].count("D"),
        )
        for t in EXTRA:
            counts[t] += int(x.get(t, 0) or 0)
        counts["score"] += 75 * int(x["cargo"]) + 25 * int(x["hostage"])
        counts["trapped"] += int(x.get("snare") == "caught")
        counts["noTool"] += int(x["stop"] == "trail-open")
        counts["noLight"] += int(x["stop"] == "light-unresolved")
        counts["wentBack"] += int(bool(x.get("back")))
        counts["paid"] += int(int(x.get("priceCp") or 0) > 0)
        counts["resolved"] += int("?" not in life)
        counts["denRest"] += int(bool(x.get("h6At")))
    return {k: F(t, len(group)) for k, t in counts.items()}


def aggregates(options):
    return {
        k: (numbers(g), previous.design.collapse(old.by_face(g)))
        for k, g in options.items()
    }


def prequalify(index, measures, k, site, arm):
    label, branch = choice(index[k], site, arm)
    return measures[k, label, branch]


def full_terms(index, measures, lv, mode, site, arm):
    for s in seeds["all"]:
        (f, a), (r, b) = [
            prequalify(index, measures, (lv, mode, s, t), site, arm)
            for t in trial.town.start.SIDES
        ]
        line = old.scoring.Opening(s, a, b)
        require(100 * line.confirmed == f["score"] - r["score"], "wrong scoring unit")
        yield line, f, r


def policies(measures, index, lv, mode):
    rows = []
    change = []
    byseat = []
    parts = {}
    ledger = defaultdict(Counter)
    for name, arm in SCENES:
        pop = list(full_terms(index, measures, lv, mode, name, arm))
        if arm == "empty":
            for a, f, r in pop:
                byseat.append(
                    dict(
                        level=lv,
                        grid=mode,
                        order=name,
                        seed=a.seed,
                        gap=100 * a.confirmed,
                        **{
                            side + "_" + z: t[z]
                            for side, t in (("full", f), ("ref", r))
                            for z in ("score", "village", "dead", "unknown")
                        },
                    )
                )
        if arm == "empty" and name in ("prior", "village", "shelter", "save"):
            for a, f, r in pop:
                for side, t in (("full", f), ("ref", r)):
                    ref = index[lv, mode, a.seed, side]
                    kind = ref["route"]
                    stat = ledger[side, kind, name]
                    stat.update(t)
                    stat["n"] += 1
        for label, ids in seeds.items():
            select = set(ids)
            data = [x for x in pop if x[0].seed in select]
            n = len(ids)
            totals = [Counter(), Counter()]
            for _, f, r in data:
                totals[0].update(f)
                totals[1].update(r)
            own, ref = totals
            require(
                len(data) == n
                and all(
                    t["dead"] + t["village"] + t["unknown"] == n * 4 for t in totals
                ),
                "censored",
            )
            mean, other = own["score"] / n, ref["score"] / n
            gap = mean - other
            base = {
                "level": lv,
                "grid": mode,
                "order": name,
                "loss": arm,
                "panel": label,
                "n": n,
            }
            detail = {
                side + "_" + t: value[t]
                for side, value in zip(("full", "ref"), totals, strict=True)
                for t in METRICS
            }
            record = (
                base
                | {
                    "full": mean,
                    "ref": other,
                    "net": gap,
                    "cargoPart": 75 * (own["cargo"] - ref["cargo"]) / n,
                    "guidePart": 25 * (own["hostage"] - ref["hostage"]) / n,
                    "retreat": own["village"] - ref["village"],
                    "low": sum(100 * x[0].low for x in data) / n,
                    "high": sum(100 * x[0].high for x in data) / n,
                }
                | detail
            )
            view = (
                old.precision.check([t[0] for t in data])
                if arm == "empty" and label == "all"
                else {}
            )
            record.update(
                {k: view.get(k, "") for k in ("observedLow", "observedHigh", "se")}
            )
            parts[name, arm, label] = record
            rows.append(record)
            if arm == "empty" and name == "prior":
                continue
            previous_row = (
                parts[PARENT[name], arm, label]
                if arm == "empty"
                else parts[name, "empty", label]
            )
            da = mean - previous_row["full"]
            db = other - previous_row["ref"]
            change.append(
                base
                | {
                    "from": previous_row["order"] + "/" + previous_row["loss"],
                    "fullDelta": da,
                    "refDelta": db,
                    "netDelta": da - db,
                    "direction": classify((da, da), (db, db)),
                    **{
                        s + "_" + k: record[s + "_" + k] - previous_row[s + "_" + k]
                        for s in ("full", "ref")
                        for k in ("cargo", "hostage", "village", "dead")
                    },
                }
            )
    byarm = [
        dict(
            level=lv,
            grid=mode,
            side=who,
            route=kind,
            order=site,
            **{s: t[s] for s in ("n", *METRICS, *EXTRA)},
        )
        for (who, kind, site), t in sorted(ledger.items())
    ]
    return rows, byseat, change, byarm


def events(measures, index, lv, mode):
    recovery = []
    shelter = []
    decisions = []
    for side in trial.town.start.SIDES:
        for label, ids in seeds.items():
            keys = [(lv, mode, s, side) for s in ids]
            won = [k for k in keys if int(index[k]["won"])]
            lost = [k for k in keys if not int(index[k]["won"])]
            params = {"level": lv, "grid": mode, "panel": label, "side": side}
            for arm, route in product(AMOUNTS, ("loss", "lossBreak")):
                total = Counter()
                for k in lost:
                    total.update(measures[k, route, arm][0])
                recovery.append(
                    params
                    | {
                        "arm": arm,
                        "camp": int(route == "lossBreak"),
                        "n": len(lost),
                        **{
                            f: total[f]
                            for f in (
                                "paid",
                                "priceCp",
                                "debtCp",
                                "wentBack",
                                "noLight",
                                "trapped",
                                "noTool",
                                *METRICS,
                                *EXTRA[2:],
                            )
                        },
                    }
                )
            for route in ("direct", "shelter", "save"):
                total = Counter()
                for k in won:
                    total.update(measures[k, route, ""][0])
                shelter.append(
                    params
                    | {
                        "action": route,
                        "n": len(won),
                        **{f: total[f] for f in ("paid", "denRest", *METRICS, *EXTRA)},
                    }
                )
            for order in trial.later.PROFILES:
                counts = Counter(index[k][order] for k in keys)
                decisions.append(
                    params
                    | {
                        "order": order,
                        "n": len(keys),
                        **{
                            k: counts[k] for k in ("loss", "earlier", "direct", "later")
                        },
                    }
                )
    return recovery, shelter, decisions


def report(rows, choices, updates, decisions2):
    options, index = assemble(rows, choices, updates, decisions2)
    amounts = aggregates(options)
    out = {
        k: []
        for k in (
            "summary",
            "paired",
            "changes",
            "breakdown",
            "recovery",
            "shelter",
            "departures",
        )
    }
    for lv, mode in product(trial.town.start.LEVELS, trial.town.start.MODES):
        for name, group in zip(
            out,
            (*policies(amounts, index, lv, mode), *events(amounts, index, lv, mode)),
            strict=True,
        ):
            out[name].extend(group)
    former, oldorder = assemble(rows, choices)
    previous_amounts = aggregates(former)
    corrected = []
    for lv, mode, site in product(
        trial.town.start.LEVELS, trial.town.start.MODES, SITES
    ):
        original = list(full_terms(oldorder, previous_amounts, lv, mode, site, "empty"))
        adjusted = list(full_terms(index, amounts, lv, mode, site, "empty"))
        for scope, ids in seeds.items():
            use = set(ids)
            t = Counter()
            for (o, f, r), (n, g, h) in zip(original, adjusted, strict=True):
                if o.seed not in use:
                    continue
                k = lv, mode, o.seed, "ref"
                require(f == g and o.seed == n.seed, "wizard changed on d8 control")
                t["netBefore"] += o.confirmed * 100
                t["netAfter"] += n.confirmed * 100
                t["role"] += int(
                    (index[k]["driver"], index[k]["route"])
                    != (oldorder[k]["driver"], oldorder[k]["route"])
                )
                t["switched"] += int(
                    choice(index[k], site, "empty")
                    != choice(oldorder[k], site, "empty")
                )
                t["diff"] += int(h["score"] != r["score"])
                for v in ("cargo", "hostage", "village", "dead", "unknown"):
                    t[v] += h[v] - r[v]
            corrected.append(
                {
                    "level": lv,
                    "grid": mode,
                    "order": site,
                    "panel": scope,
                    "n": len(ids),
                    "before": t["netBefore"] / len(ids),
                    "after": t["netAfter"] / len(ids),
                    "refChange": (t["netBefore"] - t["netAfter"]) / len(ids),
                    **{
                        v: t[v]
                        for v in (
                            "role",
                            "switched",
                            "diff",
                            "cargo",
                            "hostage",
                            "village",
                            "dead",
                            "unknown",
                        )
                    },
                }
            )
    out["corrections"] = corrected
    history = baseline.load_table("history")
    for cat in ("win", "loss"):
        counts = Counter(
            t["direction"]
            for t in out["changes"]
            if t["panel"] != "all" and (t["loss"] == "empty") == (cat == "win")
        )
        history.append(
            {
                "scope": "town-" + cat,
                "n": sum(counts.values()),
                **{k: counts[k] for k in LABELS},
            }
        )
    changes0 = Counter(
        classify((F(0), F(0)), (z["refChange"], z["refChange"]))
        for z in corrected
        if z["panel"] != "all"
    )
    history.append(
        {
            "scope": "town-hit-die",
            "n": sum(changes0.values()),
            **{k: changes0[k] for k in LABELS},
        }
    )
    out["history"] = history
    return out
