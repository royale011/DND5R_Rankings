"""Keep each common opening one vote. Physical variants are separate comparisons."""

from collections import Counter
from fractions import Fraction as F
from itertools import product

from . import captive_report
from . import slot_trials as source
from .chain_catalog import require
from .margin_review import LABELS, classify

REFERENCE = {
    "spend": "bare",
    "last": "spend",
    "two": "last",
    "protect": "two",
    "press": "protect",
    "shelter": "two",
    "screen": "shelter",
}
PANELS = ("A", "B", "all")
SHARED = (
    "safe",
    "dead",
    "unknown",
    "selfSafe",
    "selfDead",
    "othersSafe",
    "othersDead",
    "mageDead",
    "friendsDead",
    "missiles",
    "rays",
    "shields",
    "shieldUp",
    "firstLeft",
    "higherLeft",
    "conserve",
    "early",
    "earlyUsed",
    "far",
    "dodge",
    "rescue",
    "pressure",
    "custody",
    "urgent",
    "down",
    "othersDown",
    "gap",
)
TASK = {
    "1B": ("vent", "cleared", "gift", "unresolvedGift", "delivery"),
    "2A": ("kept", "escaped", "message", "arrived", "residentAlive", "residentDeaths"),
}
DIM = {
    "1B": ("score", "gift", "delivery", "safe", "dead"),
    "2A": ("arrived", "residentAlive", "kept", "message", "safe", "dead"),
}


def flag(x):
    require(str(x) in ("0", "1", "True", "False"), "not a flag")
    return int(str(x) in ("1", "True"))


def identity(t):
    return (
        (
            int(t["seed"]),
            t["geometry"],
            t["policy"],
            t["key"],
            flag(t["armor"]),
            t["planTest"],
        )
        if t["day"] == "1B"
        else (int(t["seed"]), t["mode"], flag(t["control"]), t["planTest"])
    )


def conditions(day):
    if day == "1B":
        for g, style, card, coat in product(
            ("deep", "near"), ("rush", "sweep"), ("regular", "translation"), (0, 1)
        ):
            yield (
                f"{g}/{style}/{card}/{coat}",
                ((g, style, card, coat), (g, style, "reference", 0)),
            )
    else:
        for mode in ("square", "alternating"):
            yield mode, ((mode, 0), (mode, 1))


def stats(day, row):
    c = Counter({k: int(row[k]) for k in SHARED + TASK[day]})
    require(
        c["dead"] + c["unknown"] + c["safe"] == 4
        and c["safe"] == c["selfSafe"] + c["othersSafe"]
        and c["dead"] == c["selfDead"] + c["othersDead"],
        "invalid life records",
    )
    if day == "1B":
        require(
            c["delivery"] <= c["gift"] <= c["cleared"] <= c["vent"] <= 1
            and c["gift"] + c["unresolvedGift"] <= 1,
            "unearned gift",
        )
        c["score"] = 35 * c["vent"] + F(65, 2) * (c["cleared"] + c["gift"])
    return c


def validate(day, data):
    index = {}
    for t in data:
        k = identity(t)
        require(
            t["day"] == day
            and k not in index
            and t["planTest"] in source.policies(day),
            "duplicate arm",
        )
        index[k] = t
    for q in source.queries(day):
        for p in source.policies(day):
            k = identity(q | {"planTest": p})
            t = index[k]
            require(
                all(str(t[f]) == str(v) for f, v in q.items())
                and t["history"] in source.policies(day),
                "changed opening",
            )
            other = index[(*k[:-1], t["history"])]
            require(
                t["receipt"] == other["receipt"]
                and all(
                    t[c] == other[c]
                    for c in TASK[day]
                    + (
                        "safe",
                        "dead",
                        "unknown",
                        "states",
                        "missiles",
                        "rays",
                        "shields",
                    )
                ),
                "unverified substitution",
            )
    require(
        len(index) == sum(1 for _ in source.queries(day)) * len(source.policies(day)),
        "different roster",
    )
    return index


def summarize(day, data):
    index = validate(day, data)
    totals = {k: stats(day, row) for k, row in index.items()}
    summaries = []
    deltas = []
    paired = []
    for site, (a, b) in conditions(day):
        for part in PANELS:
            seeds = [
                s
                for tag, start, n in source.SAMPLES[day]
                if part in ("all", tag)
                for s in range(start, start + n)
            ]
            n = len(seeds)
            for plan in source.policies(day):
                values = [Counter(), Counter()]
                changed = [Counter(), Counter()]
                prior = REFERENCE.get(plan)
                for s in seeds:
                    for side, k in enumerate((a, b)):
                        key = (s, *k, plan)
                        x = totals[key]
                        values[side].update(x)
                        if not prior:
                            continue
                        previous = (s, *k, prior)
                        y = totals[previous]
                        move = changed[side]
                        move["distinct"] += int(
                            index[key]["receipt"] != index[previous]["receipt"]
                        )
                        for metric in DIM[day] + (
                            "friendsDead",
                            "othersDown",
                            "missiles",
                            "rays",
                            "shields",
                            "dodge",
                            "unknown",
                        ):
                            delta = x[metric] - y[metric]
                            move[metric] += delta
                            move[metric + "Up"] += int(delta > 0)
                            move[metric + "Down"] += int(delta < 0)
                    if part != "all":
                        left, right = totals[s, *a, plan], totals[s, *b, plan]
                        paired.append(
                            dict(
                                day=day,
                                site=site,
                                part=part,
                                seed=s,
                                plan=plan,
                                **{k: left[k] - right[k] for k in DIM[day]},
                            )
                        )
                left, right = values
                base = {"day": day, "site": site, "part": part, "plan": plan, "n": n}
                record = base | {
                    label + "_" + k: x[k]
                    for label, x in zip(("team", "ref"), values, strict=True)
                    for k in TASK[day] + SHARED + (("score",) if day == "1B" else ())
                }
                record.update({"gap_" + k: F(left[k] - right[k], n) for k in DIM[day]})
                summaries.append(record)
                if prior:
                    x, y = changed
                    require(x.keys() == y.keys(), "incomplete changes")
                    record = (
                        base
                        | {"previous": prior}
                        | {
                            label + "_" + k: v
                            for label, c in zip(("team", "ref"), changed, strict=True)
                            for k, v in c.items()
                        }
                    )
                    for k in DIM[day]:
                        record["delta_" + k] = F(x[k] - y[k], n)
                        record["direction_" + k] = classify((x[k], x[k]), (y[k], y[k]))
                    deltas.append(record)
    return summaries, deltas, paired


def history(cave, street):
    full = captive_report.data(
        source.ROOT / "docs/work-notes/scout-20261222/history.csv"
    )
    for scope, group, key in (
        ("cave", cave, "score"),
        ("town-arrivals", street, "arrived"),
    ):
        # Translation has no attack choice. Do not count its repeated
        # zero differences as additional evidence on Magic Missile.
        counts = Counter(
            t["direction_" + key]
            for t in group
            if t["part"] != "all"
            and ("/translation/" not in t["site"] or t["plan"] == "spend")
        )
        full.append(
            {
                "scope": "reserve-" + scope,
                "n": sum(counts.values()),
                **{k: counts[k] for k in LABELS},
            }
        )
    return full
