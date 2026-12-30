"""First integrate every d4 inside its road departure. Match people only after that."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import mouth_ledger as ledger
from . import niche_report as source
from . import turn_population_report as policy
from . import turn_tables as tab
from .chain_catalog import require

BATCHES = {
    "main": ("whole", "listen-first"),
    "retry": ("whole", "more/listen-first"),
    "subset": ("conditions", "listen-first"),
    "scout": ("conditions", "lead/listen-first"),
    "watch": ("conditions", "wolf/listen-first"),
    "both": ("conditions", "wolf/lead/listen-first"),
}
COST = ledger.FIELDS
STATS = ledger.DATA
CONTRASTS = (
    ("listen", "follow"),
    ("listen", "noise"),
    ("listen", "stay"),
    ("correct", "listen"),
    ("correct", "react"),
    ("react", "noise"),
    ("listen", "wait"),
    ("listen", "advance"),
    ("listen", "aid"),
    ("tight", "listen"),
    ("edge", "listen"),
    ("muffled", "listen"),
    ("hurry", "listen"),
)
KEY = ("level", "grid", "seed", "side")


def address(row):
    return tuple(str(row[k]) for k in KEY)


def take(d):
    return {k: F(d[k]) for k in COST}


def enter(tag, x, priorMap, sentries):
    k = x["leaf"]
    if tag == "retry" and int(priorMap[k]["tries"]):
        return "extra"
    if tag in ("both", "scout") and int(x["rotate"]):
        return "wolf-roles" if tag == "both" and ("roles", k) in sentries else "roles"
    return "wolf" if tag in ("both", "watch") and ("sample", k) in sentries else "base"


def index(rows):
    expected = {
        (x["study"], x["leaf"])
        for x in source.rows("interrupted")
        if int(x["secondLook"])
    }
    grouped = defaultdict(dict)
    for x in rows:
        k = x["study"], x["leaf"]
        arm = x["mode"]
        require(arm in ledger.TRACKS and arm not in grouped[k], "duplicate trial")
        grouped[k][arm] = x
    require(
        expected == grouped.keys()
        and all(e.keys() == set(ledger.TRACKS) for e in grouped.values()),
        "incomplete comparison",
    )
    return grouped


def departures(rows, decisions):
    grouped = index(rows)
    universe = {q["leaf"]: q for q in source.rows("cases")}
    active = {(q["group"], q["leaf"]) for q in source.rows("actives")}
    previous = {q["receipt"]: q for q in policy.rows("receipts") if q["mode"] == "more"}
    pivot = {(q["study"], q["leaf"]): q for q in decisions}
    require(
        len(pivot) == len(decisions) and pivot.keys() <= grouped.keys(),
        "unknown decision",
    )
    runs = defaultdict(list)
    for one in universe.values():
        runs[address(one)].append(one)
    cohort = defaultdict(dict)
    selected = {v: k for k, v in BATCHES.items()}
    for x in source.rows("starts"):
        batch = selected.get((x["scope"], x["plan"]))
        if batch:
            key = address(x)
            require(key not in cohort[batch], "duplicate enrolment")
            cohort[batch][key] = x
    require(cohort.keys() == BATCHES.keys(), "missing condition")
    used = set()
    for tag in BATCHES:
        require(
            len(cohort[tag]) == (4096 if tag in ("main", "retry") else 1024),
            "missing roster",
        )
        for key, q in sorted(cohort[tag].items()):
            group = runs[key]
            faces = {(int(v["face"])) for v in group}
            require(
                len(faces) == len(group) and faces in ({0}, {1, 2, 3, 4}), "lost face"
            )
            trials = []
            for x in group:
                k = enter(tag, x, previous, active), x["leaf"]
                if k not in grouped:
                    continue
                trial = grouped[k]
                require(
                    all(
                        address(t) == key and int(t["face"]) == int(x["face"])
                        for t in trial.values()
                    ),
                    "mismatched duty",
                )
                used.add(k)
                trials.append((tab.dose(x["face"]), trial, pivot.get(k)))
            require(
                sum(w for w, _, _ in trials) == F(q["detected"]),
                "wrong activation " + repr([tag, key]),
            )
            yield tag, q, trials
    require(used == grouped.keys(), "unused observation")


def outputs(data, points):
    totals = defaultdict(Counter)
    deltas = defaultdict(list)
    origins = defaultdict(dict)
    triggers = defaultdict(Counter)
    for tag, q, trials in departures(data, points):
        base = take(q)
        lv, g, seed, seat = address(q)
        conditions = (q["part"], "all")
        for arm in ledger.TRACKS:
            group = Counter(base)
            group["n"] = 1
            for w, trial, pivot in trials:
                old = trial["follow"]
                x = trial[arm]
                group["exposed"] += w
                for k in COST:
                    group[k] += w * (int(x[k]) - int(old[k]))
                for k in STATS:
                    group[k] += w * int(x[k])
                for part in conditions:
                    b = triggers[tag, lv, g, part, seat, arm, "contact"]
                    b["n"] += w
                    for k in (
                        *COST,
                        "readyAfter",
                        "lowered",
                        "newOrder",
                        "returner",
                        "slowHome",
                        "afterUnconscious",
                        "passage",
                    ):
                        b[k] += w * int(x[k])
                    if tag not in ("main", "retry"):
                        continue
                    regular = trial["listen"]
                    marks = []
                    for rowName, marker in (
                        ("back", "back"),
                        ("later", "afterClash"),
                        ("hurt", "afterHit"),
                        ("gap", "blocked"),
                        ("switch", "newOrder"),
                        ("none", "silent"),
                    ):
                        if int(regular[marker]):
                            marks.append(rowName)
                    if int(trial["correct"]["quick"]):
                        marks.append("correction")
                    if pivot:
                        marks.extend(
                            (
                                "changed",
                                "hitBefore"
                                if int(pivot["contactHit"])
                                else "missBefore",
                            )
                        )
                    for label in marks:
                        grp = triggers[tag, lv, g, part, seat, arm, label]
                        grp["n"] += w
                        for k in (
                            *COST,
                            "readyAfter",
                            "lowered",
                            "newOrder",
                            "returner",
                            "slowHome",
                            "afterUnconscious",
                            "passage",
                        ):
                            grp[k] += w * int(x[k])
            require(
                group["safe"] + group["dead"] + group["unknown"] == 4
                and group["score"] == 75 * group["cargo"] + 25 * group["hostage"]
                and 0 <= group["hostage"] <= 1
                and 0 <= group["cargo"] <= 1,
                "invalid branch",
            )
            if arm != "follow":
                require(
                    group["silent"] + group["help"] + group["back"] + group["up"]
                    == group["exposed"],
                    "missing call",
                )
            for part in conditions:
                totals[tag, lv, g, part, seat, arm].update(group)
            origins[tag, lv, g, seed, arm][seat] = group
    paired = []
    blocks = {str(s): p for p in ("A", "B") for s in tab.town_tables.seeds[p]}
    for (tag, lv, g, s, arm), p in sorted(origins.items()):
        require(set(p) == {"full", "ref"}, "missing substitute")
        f, r = p["full"], p["ref"]
        delta = f["score"] - r["score"]
        paired.append(
            dict(
                batch=tag,
                level=lv,
                grid=g,
                part=blocks[s],
                seed=s,
                mode=arm,
                net=delta,
                **{
                    seat + "_" + k: z[k]
                    for seat, z in p.items()
                    for k in ("exposed", "back", "newOrder", *COST)
                },
            )
        )
        for x, y in CONTRASTS:
            if x != arm:
                continue
            old = origins[tag, lv, g, s, y]
            diff = delta - old["full"]["score"] + old["ref"]["score"]
            for b in (blocks[s], "all"):
                deltas[tag, lv, g, b, arm, y].append(diff)
    all_rows = []
    for (tag, lv, g, p, seat, arm), t in sorted(totals.items()):
        expected = (512 if tag in ("main", "retry") else 128) // (
            1 if p == "all" else 2
        )
        require(t["n"] == expected, "wrong denominator")
        all_rows.append(
            dict(
                batch=tag,
                level=lv,
                grid=g,
                part=p,
                side=seat,
                mode=arm,
                average=t["score"] / t["n"],
                **tab.counts(t, ("n", "exposed", *COST, *STATS)),
            )
        )
    contrasts = []
    for (tag, lv, g, p, i, j), a in sorted(deltas.items()):
        f, r, u, v = [
            totals[tag, lv, g, p, s, k] for k in (i, j) for s in ("full", "ref")
        ]
        n = f["n"]
        change = sum(a) / n
        dx = (f["score"] - u["score"]) / n
        dy = (r["score"] - v["score"]) / n
        require(len(a) == n and dx - dy == change, "different denominator")
        contrasts.append(
            dict(
                batch=tag,
                level=lv,
                grid=g,
                part=p,
                mode=i,
                other=j,
                n=n,
                team=dx,
                sub=dy,
                gap=(f["score"] - r["score"]) / n,
                original=(u["score"] - v["score"]) / n,
                delta=change,
                affected=sum(t != 0 for t in a),
                low=(sum(a) - max(a)) / (n - 1),
                high=(sum(a) - min(a)) / (n - 1),
                direction=tab.classify((dx, dx), (dy, dy)),
                **{field + "Full": f[field] - u[field] for field in COST},
                **{field + "Ref": r[field] - v[field] for field in COST},
            )
        )
    history = source.rows("history")
    for tag in BATCHES:
        for i, j in CONTRASTS:
            events = Counter(
                x["direction"]
                for x in contrasts
                if x["batch"] == tag
                and x["part"] != "all"
                and x["mode"] == i
                and x["other"] == j
            )
            history.append(
                dict(
                    scope=f"mouth/{tag}/{i}-{j}",
                    n=sum(events.values()),
                    **tab.counts(events, tab.LABELS),
                )
            )
    trials = [
        dict(
            batch=tag,
            level=lv,
            grid=g,
            part=p,
            side=seat,
            mode=arm,
            subset=scope,
            **tab.counts(
                c,
                (
                    "n",
                    *COST,
                    "readyAfter",
                    "lowered",
                    "newOrder",
                    "returner",
                    "slowHome",
                    "afterUnconscious",
                    "passage",
                ),
            ),
        )
        for (tag, lv, g, p, seat, arm, scope), c in sorted(triggers.items())
    ]
    return {
        "totals": all_rows,
        "changes": contrasts,
        "paired": paired,
        "contacts": trials,
        "history": history,
    }
