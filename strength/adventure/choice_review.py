"""Default estimates, paired ranges and confirmed changes of sign.

Each sample is a whole matched environment. Never sum per-job maxima or
concatenate favorable branches. Zero means the measured endpoint, not
an unavailable spell or an unverified future continuation.
"""

import csv
import json
from collections import defaultdict
from fractions import Fraction as F

from ..contracts import LEVELS
from ..storage import ROOT
from . import career_report
from . import choice_balance as model
from . import choice_catalog as catalog
from . import choice_days as days
from .chain_catalog import require
from .validation import digest

LABELS = ("Bard", "Wizard")
ARCHIVE = ROOT / "docs/work-notes/career-options-20261218"
names = tuple("/".join(k) for k in catalog.careers())


def schedules(books, tables):
    manifests = defaultdict(list)
    for level in range(1, 21):
        rows = json.loads((books / f"{level}.json").read_bytes())
        require(set(rows) == set(names), "unmatched careers")
        for k in catalog.careers():
            name = "/".join(k)
            data = rows[name]
            q = catalog.request(k, level)
            require(q == data["request"] and data["active"] == digest(data["profile"]), "unmatched source")
            if level > 1:
                require(manifests[name][-1]["growth"] == q["growth"][:-1], "spliced career")
            manifests[name].append(q)
            tables["growth"].append(
                {
                    "path": name,
                    "level": level,
                    "count": len(q["prepared"]),
                    "learned": json.dumps(q["growth"][-1], sort_keys=True, separators=(",", ":")),
                    "prepared": "|".join(q["prepared"]),
                    "profile": data["active"],
                    "proof": data["source"],
                    "journal": data["journal"],
                }
            )
    allplans = {}
    for who in LABELS:
        plans = []
        for k in catalog.careers():
            if k[0] != who:
                continue
            name = "/".join(k)
            plans.append(model.Route(name, catalog.branch(k), digest(manifests[name])))
        schedule = model.Schedule(plans)
        require(
            sum(w for key, w in schedule.mass.items() if schedule.paths[key].decisions[1] == "with")
            == F(1, 2),
            "a choice gained weight from enumeration",
        )
        for name, plan in sorted(schedule.paths.items()):
            style, pick, variant = plan.decisions
            tables["weights"].append(
                {
                    "class": who,
                    "path": name,
                    "style": style,
                    "choice13": pick,
                    "variant": variant,
                    "styleShare": str(schedule.nodes[(style,)]),
                    "choiceShare": str(schedule.nodes[(style, pick)]),
                    "share": str(schedule.mass[name]),
                    "history": plan.history,
                }
            )
        allplans[who] = schedule
    return allplans


def readouts(plans, rates):
    values = {k: p.describe({n: rates[n] for n in p.paths}) for k, p in plans.items()}
    return {**values, "difference": model.contrast(*[values[k] for k in LABELS])}


def point(tables, plans, label, rates):
    readings = readouts(plans, rates)
    for name, r in readings.items():
        row = {
            **label,
            "class": name,
            **model.fields(r),
            "numerator": r.point.numerator,
            "denominator": r.point.denominator,
        }
        tables["estimates"].append(row)
    for n, z in sorted(rates.items()):
        tables["individual"].append({**label, "path": n, "net": float(z)})
    return readings


def label(sample, scope, group, mode, plan, batch, metric):
    return {
        "sample": sample,
        "scope": scope,
        "group": group,
        "mode": mode,
        "plan": plan,
        "batch": batch,
        "metric": metric,
    }


def unit(value):
    # Remove accumulation noise only after checking the underlying
    # decimal-scale scores and reconstructing a common rational.
    result = F(str(value)).limit_denominator(100_000_000)
    require(0 <= result <= 1 and abs(result - value) < 1e-10, "invalid endpoint")
    return result


def matched(plans, rows, keys, condition, metric):
    expected = tuple(str(k) for k in keys)
    results = {}
    for p in plans.values():

        def cells(p=p):
            for path in p.paths:
                for key in keys:
                    x, y = rows[path, key]
                    yield model.Cell(path, str(key), condition, x[metric] * 100, y[metric] * 100)

        results.update(p.score(cells(), expected).means)
    return results


def legacy(folder, books, plans, tables, replica):
    n = days.FRESH if replica else days.N
    sample = "confirm" if replica else "first"
    seeds = days.HOLD if replica else days.old.SEEDS
    old = {}
    if not replica:
        career_report.verify(ARCHIVE)
        with (ARCHIVE / "bard-levels.csv").open(encoding="utf-8-sig") as f:
            old = {
                (r["path"], int(r["level"]), r["team"], int(r["batch"])): float(r["day"])
                for r in csv.DictReader(f)
                if r["mode"] == "hour"
            }
    seen = 0
    raw = {}
    sign = {}
    for level in range(1, 21):
        tier = next(j for j, (lo, hi) in enumerate(LEVELS, 1) if lo <= level <= hi)
        row = json.loads((folder / f"{level}.json").read_bytes())
        cards = json.loads((books / f"{level}.json").read_bytes())
        require(
            row["samples"] == n
            and row["level"] == level
            and set(row["evidence"]) == set(names)
            and row["measured"] == len({x["active"] for x in cards.values()}),
            "unpaid or absent run",
        )
        seen += row["measured"]
        actual = {}
        for path, values in sorted(row["evidence"].items()):
            require(
                len(values) == 20 and values == actual.setdefault(cards[path]["active"], values),
                "unequal shared prefix",
            )
            for j, (task, team, seed, ours, theirs, record) in enumerate(values):
                i, b = divmod(j, 4)
                primary = f"{tier}{'ABCDE'[i]}"
                require(
                    task == 5 * (tier - 1) + i and team == ("mixed", "bard")[b // 2] and seed == seeds[b % 2],
                    "different job sequence",
                )
                condition = (level, primary, team, b % 2 + 1)
                raw[path, condition] = tuple(tuple(unit(x) for x in r) for r in (ours, theirs))
                tables["daily"].append(
                    {
                        "sample": sample,
                        "path": path,
                        "level": level,
                        "day": primary,
                        "team": team,
                        "seed": seed,
                        "samples": n,
                        "party": ours[0],
                        "ref": theirs[0],
                        "net": float(100 * (raw[path, condition][0][0] - raw[path, condition][1][0])),
                        "combat": ours[1],
                        "civil": ours[2],
                        "primary": ours[3],
                        "secondary": ours[4],
                        "both": ours[5],
                        "refCombat": theirs[1],
                        "refCivil": theirs[2],
                        "refPrimary": theirs[3],
                        "refSecondary": theirs[4],
                        "refBoth": theirs[5],
                        "payments": json.dumps(record, separators=(",", ":"), sort_keys=True),
                    }
                )
            if not replica and path in ("Bard/recover/travel", "Bard/control/both"):
                for j in range(4):
                    name = "low_coverage" if "recover" in path else "control_shared_support"
                    value = sum(100 * (r[3][0] - r[4][0]) for r in values[j::4]) / 5
                    require(
                        abs(old[name, level, ("mixed", "bard")[j // 2], j % 2 + 1] - value) < 1e-8,
                        "prior verified career failed to reproduce",
                    )
        for keyset in [
            [(level, str(tier) + code, t, b) for t in ("mixed", "bard") for b in (1, 2)] for code in "ABCDE"
        ]:
            for arm, idx in (("score", 0), ("primary", 3), ("both", 5)):
                result = {}
                for batch in (0, 1, 2):
                    keys = [t for t in keyset if not batch or batch == t[-1]]
                    rates = matched(plans, raw, keys, sample, idx)
                    case = label(sample, "card", str(level), "paired", keyset[0][1], batch, arm)
                    point(tables, plans, case, rates)
                    result[batch] = rates
                sign["card", str(level), keyset[0][1], arm] = result
    for scope, addresses in (
        ("level", [(i, i, i) for i in range(1, 21)]),
        ("tier", [(i, *span) for i, span in enumerate(LEVELS, 1)]),
    ):
        for name, lo, hi in addresses:
            result = {}
            for team, batch in (("paired", 0), ("paired", 1), ("paired", 2), ("mixed", 0), ("bard", 0)):
                keys = [
                    (level, str(next(j for j, (a, b) in enumerate(LEVELS, 1) if a <= level <= b)) + c, t, k)
                    for level in range(lo, hi + 1)
                    for c in "ABCDE"
                    for t in ("mixed", "bard")
                    for k in (1, 2)
                    if (team == "paired" or t == team) and (not batch or k == batch)
                ]
                rates = matched(plans, raw, keys, sample, 0)
                point(tables, plans, label(sample, scope, str(name), team, "full", batch, "score"), rates)
                if team == "paired":
                    result[batch] = rates
            sign[scope, str(name), "full", "score"] = result
    return sign, seen


def reversals(plans, first, second, tables):
    # A crossover must use the same two witnesses in all four independent
    # batches, including those not consulted when choosing the examples.
    require(first.keys() == second.keys(), "incompatible panels")
    for key, a in first.items():
        b = second[key]
        for k in (*LABELS, "difference"):
            if k == "difference":
                pairs = [(l, r) for l in plans["Bard"].paths for r in plans["Wizard"].paths]
            else:
                pairs = [(l, None) for l in plans[k].paths]

            def difference(rows, left, right):
                return rows[left] - (rows[right] if right else 0)

            def witnesses(r, pairs=pairs):
                return {p: difference(r, *p) for p in pairs}

            values = [witnesses(panel[j]) for panel in (a, b) for j in (1, 2)]
            candidates = witnesses(b[0])
            low = min(candidates, key=candidates.get)
            high = max(candidates, key=candidates.get)
            top = {p: min(row[p] for row in values) for p in pairs}
            bottom = {p: max(row[p] for row in values) for p in pairs}
            positive = max(top, key=top.get)
            negative = min(bottom, key=bottom.get)

            def pretty(t):
                return " vs ".join(filter(None, t))

            x = readouts(plans, a[0])[k]
            y = readouts(plans, b[0])[k]
            tables["flips"].append(
                {
                    "scope": key[0],
                    "group": key[1],
                    "task": key[2],
                    "metric": key[3],
                    "class": k,
                    "first": float(x.point),
                    "confirm": float(y.point),
                    "changeOfPoint": int(x.point * y.point < 0),
                    "firstCross": int(x.flips),
                    "confirmCross": int(y.flips),
                    "low": float(candidates[low]),
                    "high": float(candidates[high]),
                    "lowCase": pretty(low),
                    "highCase": pretty(high),
                    "bothPanels": int(bottom[negative] < 0 < top[positive]),
                    "negative": pretty(negative),
                    "positive": pretty(positive),
                    "negativeMax": float(bottom[negative]),
                    "positiveMin": float(top[positive]),
                }
            )
