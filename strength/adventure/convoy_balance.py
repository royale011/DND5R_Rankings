"""Paired contrasts on exactly the same openings. No extra votes for additional drivers."""

from collections import Counter
from fractions import Fraction as F
from itertools import product

from . import convoy_follow as follow
from . import convoy_inputs as study
from . import convoy_policy as policy
from . import priority_balance as earlier
from .chain_catalog import require
from .margin_review import classify

SIDES = study.SIDES
PEOPLE = study.PEOPLE
CONTROL = ("deliver", "pursue")
STYLES = (*CONTROL, *policy.MODES, *PEOPLE)
COUNTS = (*earlier.FIELDS, "h6", "parley", "h8")
BASE = "regular-unknown"
PAIRS = (
    ("noSplit", "regular"),
    ("sameDriver", "regular"),
    ("noReport", "regular"),
    ("avoidKnown", "regular"),
    ("cautious", "regular"),
    ("regular", "bold"),
    ("deliver", "regular"),
    ("pursue", "regular"),
    ("noSplit", "window"),
    ("noSplit", "injury"),
    ("regular", "capacity"),
)


def identity(x):
    return x["source"], x["level"], x["grid"], x["seed"], x["side"]


def originals():
    for src in study.BLOCKS:
        if src == "archive":
            rows = study.a.archived()
        else:

            def decode(r):
                return {
                    k: r[k] if k in ("model", "plan", "execution", "side", "grid") else int(r[k])
                    for k in study.a.KEYS
                }

            rows = map(decode, study.prior.read(study.prior.PUBLIC / "repeat.csv.gz"))
        for x in rows:
            if x["model"] in (*CONTROL, BASE):
                yield dict(x, source=src)


def index(rows, choices, selected=None):
    book = {}
    for r in (*originals(), *rows):
        if selected and (r["source"], r["level"]) not in selected:
            continue
        k = identity(r)
        require(r["model"] in (*CONTROL, BASE, *PEOPLE), "unknown arm")
        require(
            r["total"] == 3 * r["cargo"] + r["escort"]
            and r["uncertain"] == 3 * r["cargoUnknown"] + r["open"]
            and r["total"] + r["uncertain"] <= 4
            and r["safe"] + r["dead"] + r["unknown"] == 4
            and r["safe"] == r["seatSafe"] + r["otherSafe"],
            "unbalanced outcomes",
        )
        table = book.setdefault(k, {})
        require(r["model"] not in table, "duplicated path")
        table[r["model"]] = r
    decisions = {}
    for c in choices:
        if selected and (c["source"], c["level"]) not in selected:
            continue
        k = identity(c)
        require(k not in decisions and k in book, "missing snapshot")
        decisions[k] = c
    require(decisions.keys() == book.keys(), "unspecified policy")
    for k, routes in book.items():
        d = decisions[k]
        require(
            set(routes) == {*CONTROL, BASE, *PEOPLE} and d["noSplit"] == routes[BASE]["plan"], "unpaired role"
        )
        if not d["won"]:
            require(
                all(
                    t["plan"] == "lost" and all(t[i] == routes[BASE][i] for i in COUNTS)
                    for t in routes.values()
                ),
                "road mismatch",
            )
        else:
            require(
                all(routes[p]["cargo"] == 1 and routes[p]["plan"] == p for p in PEOPLE), "incomplete delivery"
            )
        for p in policy.MODES:
            target = d[p]
            if target in PEOPLE:
                require(
                    d["won"] and d["observedAt"] and routes[target]["departure"] >= d["observedAt"],
                    "no split window",
                )
                routes[p] = routes[target]
            else:
                require(target == routes[BASE]["plan"], "unrun alternative")
                routes[p] = routes[BASE]
    return book


def reduce_team(rows):
    totals = {k: sum(x[k] for x in rows) for k in COUNTS}
    plans = Counter(r["plan"] for r in rows)
    totals.update({"chose_" + k: plans[k] for k in (*PEOPLE, *CONTROL, "regroup", "lost")})
    totals["split"] = sum(plans[p] for p in PEOPLE)
    totals["allSafe"] = sum(r["safe"] == 4 for r in rows)
    totals["nextDay"] = sum(r["day2"] for r in rows if r["plan"] in PEOPLE)
    require(sum(plans.values()) == len(rows), "missing driver or role")
    return totals


def compare(block, label, base):
    groups = {s: reduce_team([b[s][label] for b in block]) for s in SIDES}
    f, r = (groups[s] for s in SIDES)
    measured = earlier.net(groups)
    n = base["n"]

    def diff(key, people=1):
        return float(F((f[key] - r[key]) * 100, people * n))

    row = {**base, "model": label, **{k: float(F(t * 25, n)) for k, t in measured.items()}}
    same = Counter()
    for b in block:
        x, y = (b[s][label] for s in SIDES)
        if x["plan"] in PEOPLE and y["plan"] in PEOPLE:
            same["bothSplit"] += 1
            same["different"] += x["plan"] != y["plan"]
        elif x["plan"] in PEOPLE:
            same["fullOnly"] += 1
        elif y["plan"] in PEOPLE:
            same["refOnly"] += 1
    row.update({k: same[k] for k in ("bothSplit", "different", "fullOnly", "refOnly")})
    row.update(
        safe=diff("safe", 4),
        own=diff("seatSafe"),
        others=diff("otherSafe", 3),
        death=diff("dead", 4),
        unresolved=diff("unknown", 4),
        savedEarly=diff("rescued8"),
    )
    return [{**base, "model": label, "side": s, **t} for s, t in groups.items()], row


def contrast(base, block, u, v):
    deltas = []
    bounds = []
    out = {**base, "before": u, "after": v}
    for s in SIDES:
        pairs = [(b[s][u], b[s][v]) for b in block]
        unique = [(x, y) for x, y in pairs if x["execution"] != y["execution"]]
        d = sum(y["total"] - x["total"] for x, y in unique)
        deltas.append((d, d))
        bounds.append(
            (d - sum(x["uncertain"] for x, _ in unique), d + sum(y["uncertain"] for _, y in unique))
        )
        out[s] = d
        out[s + "Changes"] = len(unique)
        for k in ("cargo", "escort", "safe", "dead", "open", "unknown"):
            out[s + "_" + k] = sum(y[k] - x[k] for x, y in unique)
    return dict(out, net=out["full"] - out["ref"], direction=classify(*deltas), withOpen=classify(*bounds))


def cost(rows, base, side, choice, states):
    # Same party on the same road. Follow the other three regardless of
    # whether they reach the den. Never debit a rescue that was only possible.
    active = [(b[side][choice], b[side]["pursue"]) for b in rows if b[side][choice]["plan"] in PEOPLE]
    counts = Counter()
    for split, whole in active:
        same = follow.compare(split, whole, states)
        require(sum(same.values()) == 0, "lost member")
        counts.update(
            {
                "threeSafe": same["safe"],
                "threeDead": same["dead"],
                "threeOpen": same["unknown"],
                "moreCargo": split["cargo"] - whole["cargo"],
                "moreEscort": split["escort"] - whole["escort"],
                "driveAlone": int(split["safe"] == 1),
                "threeLost": int(split["dead"] == 3),
                "rescueOnlySplit": int(split["escort"] and not whole["escort"]),
                "rescueOnlyWhole": int(whole["escort"] and not split["escort"]),
                "onlyWholeStillOpen": int(whole["escort"] and not split["escort"] and split["open"]),
                "onlySplitStillOpen": int(split["escort"] and not whole["escort"] and whole["open"]),
                "both": int(whole["escort"] and split["escort"]),
                "bothEarly": int(whole["rescued8"] and split["rescued8"]),
                "earlyShift": split["rescued8"] - whole["rescued8"],
                "deadShift": split["dead"] - whole["dead"],
                "safeShift": split["safe"] - whole["safe"],
                "unknownShift": split["unknown"] - whole["unknown"],
            }
        )
    return {
        **base,
        "side": side,
        "model": choice,
        "splitN": len(active),
        **{
            k: counts[k]
            for k in (
                "threeSafe",
                "threeDead",
                "threeOpen",
                "moreCargo",
                "moreEscort",
                "driveAlone",
                "threeLost",
                "rescueOnlySplit",
                "rescueOnlyWhole",
                "onlyWholeStillOpen",
                "onlySplitStillOpen",
                "both",
                "bothEarly",
                "earlyShift",
                "deadShift",
                "safeShift",
                "unknownShift",
            )
        },
    }


def actual_roles(block, base):
    # Each arm has actually been played with this actor driving on *both*
    # teams, so a same-seat counterfactual is possible for this subset.
    cells = Counter()
    for b in block:
        x, y = (b[s]["regular"] for s in SIDES)
        if x["plan"] not in PEOPLE or y["plan"] not in PEOPLE:
            continue
        f, r = x["total"], y["total"]
        f2 = b["full"][y["plan"]]["total"]
        r2 = b["ref"][x["plan"]]["total"]
        cells.update(
            {
                "paired": 1,
                "diff": x["plan"] != y["plan"],
                "actual": f - r,
                "fullPlan": f - r2,
                "refPlan": f2 - r,
                "seat2": (f - r2) + (f2 - r),
                "decision2": (f - f2) + (r2 - r),
            }
        )
    require(cells["seat2"] + cells["decision2"] == 2 * cells["actual"], "decomposition")
    return {
        **base,
        **{k: cells[k] for k in ("paired", "diff", "actual", "fullPlan", "refPlan", "seat2", "decision2")},
    }


def summarize(book, states, selected=None):
    teams = []
    pairs = []
    changes = []
    branches = []
    roles = []
    for src, level, ruler, part in product(study.BLOCKS, (1, 2), study.MODES, ("all", "first", "second")):
        if selected and (src, level) not in selected:
            continue
        starts = study.BLOCKS[src]
        if part != "all":
            starts = (starts[int(part == "second")],)
        seeds = [i + s for i in starts for s in range(study.a.runs.SIZE)]
        base = {"source": src, "level": level, "grid": ruler, "part": part, "n": len(seeds)}
        block = [{side: book[src, level, ruler, seed, side] for side in SIDES} for seed in seeds]
        for label in STYLES:
            raw, gap = compare(block, label, base)
            teams.extend(raw)
            pairs.append(gap)
        for left, right in PAIRS:
            changes.append(contrast(base, block, left, right))
        for side in SIDES:
            for label in ("regular", "cautious", "bold", "capacity", "window", "injury"):
                branches.append(cost(block, base, side, label, states))
        roles.append(actual_roles(block, base))
    return {"teams": teams, "paired": pairs, "changes": changes, "branches": branches, "roles": roles}
