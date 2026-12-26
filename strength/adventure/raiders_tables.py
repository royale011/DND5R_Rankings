"""Paired 2A diagnostics, with original denominators. No ranking or tie breaking."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from .care_request_report import rows as lineage
from .chain_catalog import require
from .margin_review import LABELS, classify
from .passage_score import TARGETS

BASE = ("previous", "chase", "guard", "route")
UNITS = ("chase_units", "guard_units", "route_units", "orders", "individual", "merged")
PATHS = ("line", "sweep")
MOVE = ("advance", "advance_chase", "advance_line")
ARTS = ("south", "fire", "team", "focus", "higher")
PAIRS = (
    ("chase", "previous"),
    ("guard", "chase"),
    ("route", "guard"),
    ("route", "chase"),
    ("chase_units", "chase"),
    ("guard_units", "guard"),
    ("route_units", "route"),
    ("guard_units", "chase_units"),
    ("route_units", "guard_units"),
    ("orders", "route_units"),
    ("orders", "individual"),
    ("orders", "merged"),
    ("orders", "guard_units"),
    ("orders", "chase_units"),
    ("orders", "previous"),
    ("line", "orders"),
    ("sweep", "orders"),
    ("sweep", "line"),
    ("south", "orders"),
    ("fire", "orders"),
    ("team", "orders"),
    ("focus", "orders"),
    ("focus", "team"),
    ("higher", "orders"),
    ("advance", "orders"),
    ("advance_chase", "chase_units"),
    ("advance_line", "line"),
    ("advance", "advance_chase"),
    ("advance_line", "advance"),
)
FIXED = (
    "seed",
    "grid",
    "part",
    "side",
    "trial",
    "program",
    "trace",
    "partyStatus",
    "guardStatus",
    "reason",
    "at",
    "standing",
    "actionStamp",
    "turnOrder",
    "moveAfterAid",
    "reports",
    "legs",
    "example",
)
METRICS = (
    "kept",
    "arrived",
    "residentAlive",
    "safe",
    "selfSafe",
    "othersSafe",
    "guardStanding",
    "task",
)


def score(row):
    """In eighths. A verifiable arrival survives a later death. No new survival bonus."""
    require(
        TARGETS["2A"]
        == {
            "relic": [45, 1, "observed"],
            "evacuations": [45, 1, "observed"],
            "approach": [10, 1, "observed"],
        },
        "changed weights",
    )
    get = lambda k: int(row[k])
    lower = 360 * get("kept") + 45 * get("arrived") + 80 * get("message")
    upper = (
        lower
        + 360 * get("relicOpen")
        + 45 * get("arrivalOpen")
        + 80 * get("messageOpen")
    )
    require(0 <= lower <= upper <= 800, "impossible score bounds")
    return lower, upper


def build(records, plans):
    arms = tuple(plans)
    keys = tuple(k for k in records[0] if k not in FIXED)
    groups = defaultdict(Counter)
    seen = set()
    cases = defaultdict(dict)
    for r in records:
        g, block, seed, s, t = (
            r["grid"],
            r["part"],
            int(r["seed"]),
            r["side"],
            r["trial"],
        )
        who = (g, seed, s, t)
        require(
            who not in seen
            and t in arms
            and s in ("party", "ref")
            and g in ("square", "alternating")
            and block in ("A", "B")
            and 1 <= seed - {"A": 35122200, "B": 36122200}[block] <= 24,
            "unpaired trial",
        )
        seen.add(who)
        v = {k: int(r[k]) for k in keys}
        require(
            all(a >= 0 for a in v.values())
            and v["safe"] + v["dead"] + v["unknown"] == 4
            and v["selfSafe"] + v["othersSafe"] == v["safe"]
            and v["residentAlive"] + v["residentDeaths"] + v["residentOpen"] == 8
            and v["postDeath"] <= v["arrived"] <= 8
            and v["beforeDeath"] + v["postDeath"] == v["residentDeaths"]
            and v["guardDead"] + v["guardStanding"] + v["guardStable"] + v["guardOpen"]
            == 4
            and v["kept"] + v["escaped"] + v["relicOpen"] == 1,
            "inconsistent counts",
        )
        v["low"], v["high"] = score(v)
        cases[g, seed][s, t] = v
        for p in (block, "all"):
            b = groups[g, p, s, t]
            b.update(v)
            b["n"] += 1
    require(len(seen) == 192 * len(arms), "incomplete set")
    totals = []
    for (g, p, s, t), b in sorted(groups.items()):
        n = b["n"]
        require(n == (48 if p == "all" else 24), "lost opening")
        totals.append(
            dict(
                grid=g,
                part=p,
                side=s,
                trial=t,
                n=n,
                **{k: b[k] for k in keys},
                lowTotal=F(b["low"], 8),
                highTotal=F(b["high"], 8),
                lowMean=F(b["low"], n * 8),
                highMean=F(b["high"], n * 8),
            )
        )
    pairs = []
    diffs = []
    history = defaultdict(Counter)

    def span(b, metric):
        if metric == "task":
            return F(b["low"], 8), F(b["high"], 8)
        z = b[metric]
        return z, z

    def sub(a, b):
        return a[0] - b[1], a[1] - b[0]

    for (g, seed), v in sorted(cases.items()):
        for t in arms:
            x, y = v["party", t], v["ref", t]
            d = sub(span(x, "task"), span(y, "task"))
            pairs.append(
                dict(
                    grid=g,
                    seed=seed,
                    trial=t,
                    low=d[0],
                    high=d[1],
                    **{m: x[m] - y[m] for m in METRICS[:-1]},
                )
            )
    for g in ("square", "alternating"):
        for p in ("A", "B", "all"):
            for a, b in PAIRS:
                if not {a, b} <= set(arms):
                    continue
                for m in METRICS:
                    u, v, w, z = [
                        groups[g, p, s, t] for t in (a, b) for s in ("party", "ref")
                    ]
                    left, right, before, other = (span(k, m) for k in (u, v, w, z))
                    own = sub(left, before)
                    ref = sub(right, other)
                    gap = sub(left, right)
                    prior = sub(before, other)
                    effect = sub(own, ref)
                    category = classify(own, ref)
                    if p != "all":
                        history[a, b, m][category] += 1
                    diffs.append(
                        {
                            "grid": g,
                            "part": p,
                            "trial": a,
                            "other": b,
                            "metric": m,
                            "n": u["n"],
                            "low": gap[0],
                            "high": gap[1],
                            "beforeLow": prior[0],
                            "beforeHigh": prior[1],
                            "changeLow": effect[0],
                            "changeHigh": effect[1],
                            "teamLow": own[0],
                            "teamHigh": own[1],
                            "refLow": ref[0],
                            "refHigh": ref[1],
                            "direction": category,
                        }
                    )
    previous = lineage("history")
    for (a, b, m), counts in sorted(history.items()):
        previous.append(
            {
                "scope": f"raid/{a}-{b}/{m}",
                "n": sum(counts.values()),
                **{k: counts[k] for k in LABELS},
            }
        )
    return {"totals": totals, "pairs": pairs, "changes": diffs, "history": previous}
