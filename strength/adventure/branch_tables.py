"""Reduce equal openings *after* the conditional d4 and continuation weights.

The left endpoints are confirmed receipts. A whole unresolved task is
kept as an interval. No empirical branch frequency becomes a policy weight.
"""

from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from math import sqrt
from statistics import variance

from . import branch_precision as precision
from . import branch_roads as plan
from . import repeated_scoring as scoring
from .chain_catalog import require
from .margin_review import LABELS, classify

SITES = plan.NODES
R = plan.SIZES[-1]
EXACT = scoring.Site("d4", "exact", (F(1, 4),) * 4)
STAT = (
    "cargo",
    "hostage",
    "lost",
    "guideDead",
    "post",
    "west",
    "den",
    "village",
    "dead",
    "unknown",
    "openCargo",
    "openHostage",
)
FIELDS = ("side", "level", "seed", "grid")


def address(row):
    return row["side"], int(row["level"]), int(row["seed"]), row["grid"]


def flag(row, name):
    value = row[name]
    require(value in ("0", "1", 0, 1), "not a binary result")
    return int(value)


def domains(group):
    if not group:
        return set()
    require(set(group) in ({0}, {1, 2, 3, 4}), "partial investigation roll")
    require(
        sum(flag(t, "forced") for t in group.values()) == len(group) - 1,
        "no ordinary face",
    )
    return set(group)


def facts(x):
    life = x["life"]
    require(set(life) <= set("DV?") and len(life) == 4, "lost seat")
    t = {k: flag(x, k) for k in STAT if k not in ("lost", "village", "dead", "unknown")}
    t.update(
        lost=int(x["stop"] == "road-not-cleared"),
        village=life.count("V"),
        dead=life.count("D"),
        unknown=life.count("?"),
    )
    require(
        not (t["cargo"] and t["openCargo"])
        and not (t["hostage"] and (t["openHostage"] or t["guideDead"])),
        "receipt conflict",
    )
    return t


def leaf(row):
    data = facts(row)
    low = F(3 * data["cargo"] + data["hostage"], 4)
    # Conservative screen, including branches cut off by coverage. Only a
    # confirmed death excludes delivery of this particular living hostage.
    high = 1 - F(data["guideDead"], 4)
    return scoring.Leaf(row["receipt"], low, high)


def exact(group, fn):
    require(domains(group), "missing conditional outcome")
    if 0 in group:
        return fn(group[0])
    # Provenance of the ordinary trajectory binds the sibling support.
    origin = next(x["receipt"] for x in group.values() if not int(x["forced"]))
    return scoring.Node(
        "d4", tuple(scoring.Edge(i - 1, origin, fn(group[i])) for i in range(1, 5))
    )


def by_face(group):
    return exact(group, leaf)


def avg(rows):
    return sum(rows, F(0)) / len(rows)


def confirmed(rows):
    return avg([leaf(x).low for x in rows.values()])


def index(data):
    cells = defaultdict(dict)
    for x in data:
        site = x["site"]
        k = address(x)
        i = int(x["rep"])
        require(
            (site == "day" and i == 0) or (site in SITES and 0 <= i < R), "unknown cell"
        )
        box = cells[k, site, i]
        face = int(x["face"])
        require(face not in box, "duplicate face")
        box[face] = x
    return dict(cells)


def validate(cells, pilot, sites=SITES, count=R):
    seen = set()
    for (k, node, i), group in cells.items():
        if node != "day":
            continue
        seen.add((k, node, i))
        faces = domains(group)
        require(faces, "empty opening")
        if k[2] not in pilot:
            continue
        for n in sites:
            eligible = {f for f, r in group.items() if int(r[n])}
            if not eligible:
                continue
            if n == "post":
                require(faces == eligible, "post starts before d4")
            origins = {}
            for j in range(count):
                pos = k, n, j
                more = cells.get(pos)
                require(more is not None, "unrun child")
                seen.add(pos)
                if n == "post":
                    domains(more)
                else:
                    require(set(more) == eligible, "missing or extra arrival")
                for face, r in more.items():
                    key = 0 if n == "post" else face
                    require(
                        r["prefix"]
                        and origins.setdefault(key, r["prefix"]) == r["prefix"],
                        "unmatched history",
                    )
                    if not j:
                        base = group[face]
                        require(
                            all(
                                str(r[field]) == str(base[field])
                                for field in (
                                    "cargo",
                                    "hostage",
                                    "life",
                                    "cut",
                                    "stop",
                                    "guideDead",
                                    "forced",
                                    "openCargo",
                                    "openHostage",
                                )
                            ),
                            "different anchor copy",
                        )
    require(seen == cells.keys(), "unregistered continuation")


def split(cells, k, node, count):
    base = cells[k, "day", 0]
    if not node or (k, node, 0) not in cells:
        return by_face(base)
    branches = [cells[k, node, i] for i in range(count)]
    if node == "post":
        return scoring.Node(
            node,
            tuple(
                scoring.Edge(i, next(iter(row.values()))["prefix"], by_face(row))
                for i, row in enumerate(branches)
            ),
        )

    def after(x):
        if not int(x[node]):
            return leaf(x)
        f = int(x["face"])
        return scoring.Node(
            node,
            tuple(
                scoring.Edge(i, row[f]["prefix"], leaf(row[f]))
                for i, row in enumerate(branches)
            ),
        )

    return exact(base, after)


def readings(cells, seeds, level, grid, site=None, count=1):
    design = scoring.Design(
        (EXACT,) if not site else (EXACT, scoring.Site.repeat(site, count))
    )

    def tree(seed, side):
        return split(cells, (side, level, seed, grid), site, count)

    pairs = [
        scoring.Pair(seed, tree(seed, "full"), tree(seed, "ref")) for seed in seeds
    ]
    return scoring.cohort(design, seeds, pairs)


def stats(cells, seeds, level, grid, side):
    values = Counter()
    for seed in seeds:
        group = cells[(side, level, seed, grid), "day", 0]
        for row in group.values():
            for k, v in facts(row).items():
                values[k] += F(v, len(group))
            values["executions"] += 1
    return values


def blocks(cells):
    result = []
    reasons = []
    for l, g in product(plan.LEVELS, plan.GRIDS):
        head = {"level": l, "grid": g}
        dev = plan.seeds(0, plan.DEVELOP)
        held = plan.seeds(plan.DEVELOP, plan.END)
        samples = {
            "pilot": dev,
            "all": dev + held,
            **{f"check{n}": held[:n] for n in plan.CHECKS},
            "A": held[0::4] + held[1::4],
            "B": held[2::4] + held[3::4],
            **{f"block{j + 1}": held[j::4] for j in range(4)},
        }
        for name, seeds in samples.items():
            pair = readings(cells, seeds, l, g)
            totals = {s: stats(cells, seeds, l, g, s) for s in plan.SIDES}
            measured = precision.check(pair)
            lo, hi = totals["full"], totals["ref"]
            require(
                (
                    75 * (lo["cargo"] - hi["cargo"])
                    + 25 * (lo["hostage"] - hi["hostage"])
                )
                / len(seeds)
                == measured["confirmed"],
                "delivery score changed",
            )
            flags = {
                "goal" + str(t): precision.next_step(
                    measured, t, limit=max(len(seeds), plan.CHECKS[-1])
                )
                for t in plan.PLAN["tolerancePP"]
            }
            result.append(
                head
                | {"group": name}
                | measured
                | flags
                | {s + "_" + k: v for s, a in totals.items() for k, v in a.items()}
            )
        exits = Counter()
        for s in plan.SIDES:
            for seed in held:
                b = cells[(s, l, seed, g), "day", 0]
                for x in b.values():
                    if not int(x["cargo"]):
                        exits["cargo", s, x["stop"]] += F(1, len(b))
                    if not (int(x["hostage"]) or int(x["guideDead"])):
                        exits["hostage", s, x["stop"]] += F(1, len(b))
        for (item, s, stop), n in sorted(exits.items()):
            reasons.append(head | {"item": item, "side": s, "stop": stop, "n": n})
    return result, reasons


def projection(cells, k, node, j):
    base = cells[k, "day", 0]
    children = cells.get((k, node, j), {})
    # An opening not at the node retains its entire previous result.
    reweighted = children if children and node == "post" else base | children
    domains(reweighted)
    return confirmed(reweighted), len(children), len(base)


def pilot(cells):
    details = []
    table = []
    sims = []
    dev = plan.seeds(0, plan.DEVELOP)
    for l, g, node in product(plan.LEVELS, plan.GRIDS, SITES):
        head = {"level": l, "grid": g, "site": node}
        pairs = []
        for seed in dev:
            delta = []
            spent = []
            eligible = set()
            for j in range(R):
                a, b = (projection(cells, (s, l, seed, g), node, j) for s in plan.SIDES)
                delta.append((a[0] - b[0]) * 100)
                spent.append(a[1] + b[1])
                if a[1]:
                    eligible.add("full")
                if b[1]:
                    eligible.add("ref")
            pairs.append((seed, delta, a[2] + b[2], spent, eligible))
            details.append(
                head
                | {"seed": seed, "sides": len(eligible), "base": a[2] + b[2]}
                | {f"d{j}": d for j, d in enumerate(delta)}
                | {f"calls{j}": v for j, v in enumerate(spent)}
            )
        for name, part in (
            ("pilot", pairs),
            ("A", [z for z in pairs if z[0] < plan.PREFIXES[2]]),
            ("B", [z for z in pairs if z[0] >= plan.PREFIXES[2]]),
        ):
            n = len(part)
            require(n == (64 if name == "pilot" else 32), "wrong pilot")
            between, within = precision.components([r[1] for r in part])
            fixed = max(F(0), between)
            first = sum(r[2] for r in part)
            incremental = avg([sum(r[3][i] for r in part) for i in range(1, R)])
            ratio = incremental / first
            for count in plan.SIZES:
                chosen = [x[0] for x in part]
                actual = readings(cells, chosen, l, g, node, count)
                means = [avg(v[1][:count]) for v in part]
                require(
                    [100 * z.confirmed for z in actual] == means,
                    "weights changed across the tree",
                )
                residual = fixed + within / count
                # Expected extra cost per additional copy, fitted to all
                # seven additions. Keep the cost actually paid separately.
                cost = 1 + (count - 1) * ratio
                factor = cost * residual / (fixed + within) if fixed + within else None
                base = readings(cells, chosen, l, g)
                own, ref = [
                    100
                    * avg(
                        [
                            getattr(x, side)[0] - getattr(y, side)[0]
                            for x, y in zip(actual, base, strict=True)
                        ]
                    )
                    for side in ("own", "ref")
                ]
                bounds = scoring.paired_bounds(actual)
                require(
                    avg(means) - avg([z.confirmed * 100 for z in base]) == own - ref,
                    "different comparator",
                )
                table.append(
                    head
                    | {
                        "group": name,
                        "n": n,
                        "copies": count,
                        "eligible": sum(bool(x[-1]) for x in part),
                        "one": sum(len(x[-1]) == 1 for x in part),
                        "both": sum(len(x[-1]) == 2 for x in part),
                        "base": first,
                        "calls": first + sum(sum(x[3][1:count]) for x in part),
                        "gap": avg(means),
                        "low": 100 * bounds["low"],
                        "high": 100 * bounds["high"],
                        "variance": variance(means),
                        "se": sqrt(float(variance(means)) / n),
                        "betweenRaw": between,
                        "within": within,
                        "between": fixed,
                        "costRatio": ratio,
                        "ratio": factor,
                        "limitRatio": within / (count * fixed + within)
                        if count > 1 and fixed + within
                        else None,
                        "own": own,
                        "ref": ref,
                        "net": own - ref,
                        "direction": classify((own, own), (ref, ref)),
                    }
                )
                if name != "pilot":
                    continue
                # Compare with more openings, budget based only on pilot cost.
                # Balance the four source streams and cap by available openings.
                blocks = min(plan.END, int(cost * n / 4))
                alt = plan.seeds(0, blocks)
                fresh = readings(cells, alt, l, g)
                sims.append(
                    head
                    | {
                        "copies": count,
                        "openings": len(alt),
                        "capped": int(cost * n > 512),
                        "calls": sum(
                            len(cells[(s, l, z, g), "day", 0])
                            for z in alt
                            for s in plan.SIDES
                        ),
                        "gap": avg([100 * x.confirmed for x in fresh]),
                        "se": sqrt(
                            float(variance([100 * x.confirmed for x in fresh]))
                            / len(alt)
                        ),
                    }
                )
    return table, details, sims


def recommend(table):
    """Pre-release sensitivity screen. Never choose a count by net score."""
    selected = []
    for level, mode in product(plan.LEVELS, plan.GRIDS):
        group = {
            (x["site"], x["copies"], x["group"]): x
            for x in table
            if (x["level"], x["grid"]) == (level, mode)
        }
        for percent in (0, 10, 20):
            choices = []
            for site, r in product(SITES, plan.SIZES[1:]):
                full, left, right = [group[site, r, t] for t in ("pilot", "A", "B")]
                parts = [e["ratio"] for e in (full, left, right)]
                if all(v is not None and v < 1 for v in parts) and parts[0] <= F(
                    100 - percent, 100
                ):
                    choices.append((parts[0], r, site))
            best = min(choices, default=(F(1), 1, "day"))
            selected.append(
                {
                    "level": level,
                    "grid": mode,
                    "gain": percent,
                    "site": best[2],
                    "copies": best[1],
                    "ratio": best[0],
                }
            )
    return selected


def history(table):
    rows = plan.prior.read_table(plan.prior.PUBLIC / "history.csv")
    counts = Counter(
        t["direction"] for t in table if t["copies"] > 1 and t["group"] != "pilot"
    )
    return rows + [
        {
            "scope": "nested-1A-pilot",
            "n": sum(counts.values()),
            **{k: counts[k] for k in LABELS},
        }
    ]


def totals(base, leaves):
    cells = index(base + leaves)
    dev = plan.seeds(0, plan.DEVELOP)
    expected = {
        (s, l, seed, g)
        for s, l, seed, g in product(
            plan.SIDES, plan.LEVELS, plan.seeds(0, plan.END), plan.GRIDS
        )
    }
    require(
        {k for k, site, j in cells if site == "day"} == expected, "road or party absent"
    )
    validate(cells, set(dev))
    summary, missing = blocks(cells)
    trials, deltas, alt = pilot(cells)
    return {
        "openings": summary,
        "pending": missing,
        "pilots": trials,
        "paired": deltas,
        "equal_cost": alt,
        "selection": recommend(trials),
        "effects": effects(cells, trials),
        "history": history(trials),
    }


def effects(cells, table):
    """Attribute shifts to receipts. A changed estimate is not a new strategy."""
    ids = plan.seeds(0, plan.DEVELOP)

    def parts(cell):
        return [
            avg([F(z) for z in col])
            for col in zip(
                *[
                    (
                        int(x["cargo"]),
                        int(x["hostage"]),
                        x["life"].count("V"),
                        x["life"].count("D"),
                    )
                    for x in cell.values()
                ],
                strict=True,
            )
        ]

    def weighted(key, node, j):
        base = cells[key, "day", 0]
        extra = cells.get((key, node, j), {})
        actual = extra if node == "post" and extra else base | extra
        return parts(actual)

    rows = []
    for entry in table:
        n = entry["copies"]
        if n <= 1:
            continue
        a = entry["group"]
        seeds = [s for s in ids if a == "pilot" or (s < plan.PREFIXES[2]) == (a == "A")]
        node, l, mode = entry["site"], entry["level"], entry["grid"]
        result = {
            k: entry[k]
            for k in (
                "level",
                "grid",
                "site",
                "group",
                "copies",
                "direction",
                "own",
                "ref",
                "net",
            )
        }
        for side, col in zip(plan.SIDES, ("own", "ref"), strict=True):
            tally = Counter()
            for seed in seeds:
                key = (side, l, seed, mode)
                variants = [weighted(key, node, j) for j in range(n)]
                change = [avg(xs) - xs[0] for xs in zip(*variants, strict=True)]
                tally["changed"] += int(bool(change[0] or change[1]))
                for name, d in zip(
                    ("cargo", "hostage", "village", "dead"), change, strict=True
                ):
                    tally[name] += d
            require(
                (75 * tally["cargo"] + 25 * tally["hostage"]) / len(seeds)
                == entry[col],
                "unexplained shift",
            )
            result.update({side + "_" + k: t for k, t in tally.items()})
        rows.append(result)
    return rows
