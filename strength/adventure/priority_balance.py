"""Equal requirements within one slot. Never average tactics, draws or ranks."""

from collections import Counter
from fractions import Fraction as F
from itertools import product

from . import current_bank, grid_policy
from .chain_catalog import require
from .choice_balance import weights
from .margin_review import classify
from .priority_audit import AUTONOMY, SIDES, j
from .priority_runs import BLOCKS, ORDERS, SIZE

# This review grants a comparison within 1A only. The second level is a
# transfer check, never another slot. A different brief requires a fresh review.
SLOT = (1, 1, "1A")
FIELDS = (
    "cargo",
    "escort",
    "cargoUnknown",
    "open",
    "total",
    "uncertain",
    "safe",
    "seatSafe",
    "otherSafe",
    "dead",
    "unknown",
    "rescued8",
    "guide",
    "pit",
)
MIX = weights(ORDERS)
STYLES = (*ORDERS, AUTONOMY)


def allocation(first="militia"):
    rows = []
    for tier in range(1, 5):
        p = current_bank.plan(tier, first=first)
        base = p.allocation()
        require(not p.gaps and sum(base.values()) == 1, "incomplete tier")
        for case in p.cases:
            orig = base[case.level, case.key]
            chosen = (tier, case.level, case.key) == SLOT
            if chosen:
                require((case.book, case.chain, case.outcomes) == ("pabtso", "1A", ("1A",)), "changed day")
            row = {"tier": tier, "level": case.level, "day": case.key, "original": str(orig)}
            for order, share in MIX.items():
                row[order] = str(orig * share if chosen else 0)
            row["unchanged"] = str(0 if chosen else orig)
            require(sum(F(row[k]) for k in (*ORDERS, "unchanged")) == orig, "weight leakage")
            rows.append(row)
    require(sum(r["unchanged"] == "0" for r in rows) == 1, "lost target")
    return rows


def check(x):
    require(all(type(x[k]) is int and x[k] >= 0 for k in FIELDS), "invalid trial")
    require(
        x["cargo"] + x["cargoUnknown"] <= 1
        and x["escort"] + x["open"] <= 1
        and x["total"] == 3 * x["cargo"] + x["escort"]
        and x["uncertain"] == 3 * x["cargoUnknown"] + x["open"]
        and x["seatSafe"] + x["otherSafe"] == x["safe"]
        and x["unknown"] + x["dead"] + x["safe"] == 4,
        "objective or survival changed",
    )
    require(
        x["model"] in (*STYLES, "regroup", "camp")
        and x["side"] in SIDES
        and x["plan"] in (("lost", *ORDERS, "regroup") if x["model"] == AUTONOMY else ("lost", x["model"])),
        "unreviewed assignment",
    )


def index(rows, source):
    seeds = {i + j for i in BLOCKS[source] for j in range(SIZE)}
    roster = set(product((1, 2), grid_policy.MODES, seeds))
    book = {}
    for r in rows:
        check(r)
        key = r["level"], r["grid"], r["seed"]
        tag = r["model"], r["side"]
        table = book.setdefault(key, {})
        # A second copy of one result cannot buy a further share.
        require(key in roster and table.get(tag, r) == r, "different or unmatched replay")
        table[tag] = r
    require(set(book) == roster, "missing opening")
    for b in book.values():
        for side in SIDES:
            require(all((a, side) in b for a in STYLES), "missing paired order")
            d, p, a = [b[k, side] for k in STYLES]
            require((d["plan"] == "lost") == (p["plan"] == "lost") == (a["plan"] == "lost"), "changed ambush")
            if a["plan"] == "lost":
                require(all(d[k] == p[k] for k in FIELDS) and d["total"] == 0, "reward after road loss")
            selected = "deliver" if a["plan"] == "lost" else a["plan"]
            require(
                (selected, side) in b and all(a[k] == b[selected, side][k] for k in (*FIELDS, "execution")),
                "unsupported autonomous outcome",
            )
    return book


def net(pair):
    f, r = (pair[s] for s in SIDES)
    gap = f["total"] - r["total"]
    uc = 3 * (f["cargoUnknown"] - r["cargoUnknown"])
    uh = f["open"] - r["open"]
    return {
        "full": f["total"],
        "ref": r["total"],
        "net": gap,
        "low": gap - r["uncertain"],
        "high": gap + f["uncertain"],
        "cargo": 3 * (f["cargo"] - r["cargo"]),
        "escort": f["escort"] - r["escort"],
        # Stress test only. Give any unresolved cargo on both teams a common
        # completion fraction, and similarly for escort. No assumed likelihood.
        "sharedLow": gap + min(0, uc) + min(0, uh),
        "sharedHigh": gap + max(0, uc) + max(0, uh),
    }


def combine(results, share=F(1, 2)):
    require(set(results) == set(MIX) and type(share) is F and 0 <= share <= 1, "different requirements")
    a, b = (results[k] for k in ORDERS)
    require(a.keys() == b.keys(), "unequal comparison")
    return {k: (1 - share) * a[k] + share * b[k] for k in a}


def evaluate(base, block):
    # Sum one in-order difference per opening. The unit is a quarter-day.
    n = len(block)
    groups = {}
    teams = []
    records = []
    for arm in STYLES:
        pair = {}
        for side in SIDES:
            observations = [row[arm, side] for row in block]
            pair[side] = {k: sum(z[k] for z in observations) for k in FIELDS}
            counts = Counter(z["plan"] for z in observations)
            teams.append(
                dict(
                    **base,
                    model=arm,
                    side=side,
                    **pair[side],
                    **{"chose_" + k: counts[k] for k in (*ORDERS, "regroup", "lost")},
                )
            )
        out = net(pair)
        assigned = Counter()
        for row in block:
            x, y = [row[arm, s] for s in SIDES]
            key = "road" if "lost" in (x["plan"], y["plan"]) else "both"
            assigned[key] += x["total"] - y["total"]
            assigned[key + "N"] += 1
        require(assigned["road"] + assigned["both"] == out["net"], "unreported starters")
        groups[arm] = {**out, **{k: assigned[k] for k in ("road", "both")}}
    both = {k: groups[k] for k in ORDERS}
    combined = combine(both)
    scale = F(25, n)
    by_seed = []
    swap = Counter()
    for row in block:
        arms = {a: row[AUTONOMY, a] for a in SIDES}
        for side in SIDES:
            for order in (*ORDERS, "regroup"):
                if (order, side) in row:
                    arms[side, order] = row[order, side]
        u, v = j.sequence(arms, "full", "ref")
        w, z = j.sequence(arms, "ref", "full")
        swap.update({"observed": u - w, "common2": u - z + v - w, "choice2": u - v + z - w})
        changes = [net({s: row[a, s] for s in SIDES}) for a in ORDERS]
        by_seed.append(sum(d["net"] for d in changes))
        swap["flips"] += changes[0]["net"] * changes[1]["net"] < 0
        swap["forcedFlips"] += (
            changes[0]["high"] < 0 < changes[1]["low"] or changes[1]["high"] < 0 < changes[0]["low"]
        )
    require(
        sum(by_seed) == 2 * combined["net"]
        and 2 * swap["observed"] == swap["common2"] + swap["choice2"]
        and swap["observed"] == groups[AUTONOMY]["net"],
        "unpaired contrast",
    )
    for label, result in [*groups.items(), ("equal", combined)]:
        records.append(dict(**base, model=label, **{k: float(v * scale) for k, v in result.items()}))
    compare = dict(
        **base,
        roadCases=assigned["roadN"],
        bothCases=assigned["bothN"],
        changedSign=swap["flips"],
        forced=swap["forcedFlips"],
        common=float(swap["common2"] * scale / 2),
        choice=float(swap["choice2"] * scale / 2),
        autonomous=float(swap["observed"] * scale),
        maxShift=float(abs(both["deliver"]["net"] - both["pursue"]["net"]) * scale / 2),
    )
    for rescue in (0, 25, 50, 75, 100):
        compare["rescue" + str(rescue)] = float(scale * combine(both, F(rescue, 100))["net"])
    if base["source"] == "archive":
        camp = {
            m: sum(row[m, "full"]["total"] - row[m, "ref"]["total"] for row in block)
            for m in ("camp", "regroup")
        }
        require(camp["camp"] == camp["regroup"], "not equivalent overnight controls")
        for copies in (1, 2, 10):
            compare["falseVotes" + str(copies)] = float(
                scale * (2 * combined["net"] + copies * camp["camp"]) / (2 + copies)
            )
    else:
        for copies in (1, 2, 10):
            compare["falseVotes" + str(copies)] = ""
    return teams, records, compare


def move(base, block, before, after):
    delta = []
    bounds = []
    for s in SIDES:
        pairs = [(r[before, s], r[after, s]) for r in block]
        change = sum(y["total"] - x["total"] for x, y in pairs)
        delta.append((change, change))
        distinct = [(x, y) for x, y in pairs if x["execution"] != y["execution"]]
        bounds.append(
            (
                change - sum(x["uncertain"] for x, y in distinct),
                change + sum(y["uncertain"] for x, y in distinct),
            )
        )
    return dict(
        **base,
        before=before,
        after=after,
        full=delta[0][0],
        ref=delta[1][0],
        net=delta[0][0] - delta[1][0],
        direction=classify(*delta),
        withOpen=classify(*bounds),
    )


def panels(source, rows):
    book = index(rows, source)
    teams = []
    outcomes = []
    sensitivity = []
    changes = []
    for lv, grid, part in product((1, 2), grid_policy.MODES, ("all", "first", "second")):
        blocks = BLOCKS[source]
        starts = blocks if part == "all" else (blocks[int(part == "second")],)
        block = [book[lv, grid, start + z] for start in starts for z in range(SIZE)]
        base = {"source": source, "level": lv, "grid": grid, "part": part, "n": len(block)}
        stats, points, stress = evaluate(base, block)
        teams.extend(stats)
        outcomes.extend(points)
        sensitivity.append(stress)
        for a, b in (("deliver", "pursue"), ("deliver", AUTONOMY), ("pursue", AUTONOMY)):
            changes.append(move(base, block, a, b))
    return {"teams": teams, "points": outcomes, "sensitivity": sensitivity, "changes": changes}
