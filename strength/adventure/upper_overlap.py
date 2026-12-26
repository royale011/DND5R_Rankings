"""Effect of an unresolved upper-room outcome. Do not infer a probability of recovery.

The contract is always delivery. Calculate the possible difference exactly,
first without linkage, then with progressively stronger hypothetical linkage.
All other results are held fixed to isolate this one uncertainty.
"""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import current_bank
from strength.adventure import delivery_bounds as audit
from strength.adventure import rotation_scoring as trials
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.contracts import GROUP_WEIGHTS
from strength.scale import Calibration

BASE = ROOT / "docs/work-notes"
PUBLIC = BASE / "upper-overlap-20261226"
SCALE = BASE / "tier-adventure-days/field-trial/conversion.csv"
SAMPLES = ("a", "b", "all")
RULES = ("separate", "snapshot", "matched", "opening", "common")
CASE = audit.blast
SETTINGS = ("original", "farmer")


def factor():
    # No calibration at the observation level. Just the absolute
    # contribution *before* clipping; the other levels are not observed.
    weights = current_bank.plan(3).allocation()
    require(
        weights[13, "pyarados"] == weights[13, "colossus"] == F(1, 12)
        and GROUP_WEIGHTS["days"] == 0.5,
        "changed placement",
    )
    [c] = [z for z in data(SCALE) if z["Tier"] == "3"]
    return (
        100
        * 2
        * F(str(GROUP_WEIGHTS["days"]))
        * weights[13, "colossus"]
        * F(str(Calibration(0, 0, 1).step))
        * F(c["每pp斜率"])
    )


def subjects():
    first = {}
    openings = []
    seen = set()
    statuses = Counter()
    with lzma.open(CASE.PUBLIC / CASE.TAPE) as f:
        for (j, case, items), line in zip(CASE.run.cases(), f, strict=True):
            seed, declarations = json.loads(line)
            require(seed == case[0] and j == len(openings), "misaligned start")
            openings.append(trials.Start(*case))
            for line_in, detail in zip(items, declarations, strict=True):
                checks = CASE.inspect(case, line_in, detail)
                for (key, value), raw in zip(checks, detail[4], strict=True):
                    uid = key, seed
                    require(uid not in seen, "repeated deployment")
                    seen.add(uid)
                    if value["upper"]:
                        statuses["upper"] += 1
                        if value["unresolvedUpper"]:
                            who = raw[2][0]
                            # Crossing the boundary sets active=False even for
                            # someone still at positive HP. Use the exit and
                            # health witnesses; do not read combat eligibility.
                            require(
                                who
                                and not who & raw[2][3]
                                and who & raw[2][1] == who
                                and all(
                                    p[2] > 0 and not p[5]
                                    for p in raw[3][4]
                                    if p[1] == "outside"
                                ),
                                "unsupported outside status",
                            )
                            first[uid] = digest([raw[2], raw[3], raw[5]])
                    statuses["ground"] += value["completed"]
    trials.Rotation((tuple(openings[:286]), tuple(openings[286:])))
    require(
        (statuses["upper"], len(first), statuses["ground"]) == (5187, 4807, 222),
        "different ending",
    )
    return openings, first


def mask(people, keys, rows):
    return Counter(
        {
            (o.seed, i, rows[k, o.seed]): 1
            for o in people
            for i, k in enumerate(keys)
            if (k, o.seed) in rows
        }
    )


def changes(a, b, link):
    require(link in RULES, "unknown coupling")
    if link == "separate":
        return -sum(b.values()), sum(a.values())

    def group(key):
        return (
            key
            if link == "snapshot"
            else key[:2]
            if link == "matched"
            else key[0]
            if link == "opening"
            else 0
        )

    total = Counter()
    for sign, cells in ((1, a), (-1, b)):
        for key, v in cells.items():
            total[group(key)] += sign * v
    return sum(min(x, 0) for x in total.values()), sum(
        max(x, 0) for x in total.values()
    )


def locate(lo, hi):
    require(lo <= hi, "inverted interval")
    return (
        "higher" if lo > 0 else "lower" if hi < 0 else "level" if lo == hi else "open"
    )


def evaluate():
    actors = []
    comparisons = []
    condensed = []
    points = factor()
    records = data(audit.PUBLIC / "intervals.csv")
    source = {
        (r["input"], r["grid"], r["exit"], r["batch"], r["style"], r["name"]): r
        for r in records
        if r["condition"] == "lit"
    }
    require(len(source) == 288, "incomplete paired collection")
    historical = {
        (v["input"], v["grid"], v["exit"], v["name"]): v
        for v in data(CASE.PUBLIC / "sensitivity.csv")
    }
    order, ledger = subjects()
    for kit, g, mode, wave in product(
        SETTINGS, ("square", "alternating"), ("same", "fast"), SAMPLES
    ):
        cohort = order if wave == "all" else order[:286] if wave == "a" else order[286:]
        n = len(cohort)
        weights = F(1, 4 * n)
        reserve = ("original", "reserve", "off", g, mode)
        other = mask(cohort, [reserve, reserve], ledger)
        prefix = {
            "origin": kit,
            "grid": g,
            "exit": mode,
            "batch": wave,
            "starts": n,
        }
        by = {}
        ref = {}
        for name in audit.GROUPS:
            keys = [
                (kit, "archer", name, g, mode),
                ("original", "front", name, g, mode),
            ]
            cells = mask(cohort, keys, ledger)
            prior = [source[kit, g, mode, wave, k[1], name] for k in keys]
            require(
                all(int(x["starts"]) == n for x in prior)
                and all(len(other) <= 2 * int(x["reserveUpperRoom"]) for x in prior),
                "wrong cohort",
            )
            for role, row in enumerate(prior):
                q = tuple(
                    row[k]
                    for k in (
                        "reserveConfirmed",
                        "reserveAdded",
                        "reserveOpen",
                        "reserveUpperRoom",
                    )
                )
                require(
                    ref.setdefault("control", q) == q
                    and sum(i == role for _, i, _ in cells) <= int(row["upperRoom"]),
                    "unmatched comparison",
                )
            v = sum(F(x["deliveryTwoTasks"]) for x in prior) / 2
            require(
                all(
                    F(x["deliveryKnown"])
                    == F(int(x["confirmed"]) - int(x["reserveConfirmed"]), n)
                    for x in prior
                ),
                "not delivery",
            )
            if wave == "all":
                check = historical[kit, g, mode, name]
                require(
                    len(cells) == int(check["upperWithWalkers"])
                    and len(other) == 2 * int(check["reserveUpperWithWalkers"])
                    and sum(F(x["removalTwoTasks"]) for x in prior) / 2
                    == F(check["conditional"]),
                    "wrong exposure or milestone",
                )
            by[name] = (v, cells)
            a, b = changes(cells, other, "separate")
            actors.append(
                dict(
                    **prefix,
                    name=name,
                    actor=len(cells),
                    control=len(other) // 2,
                    confirmedPair=v,
                    actorRoom=len(cells) * weights,
                    referenceRoom=len(other) * weights,
                    low=(v + a * weights) * points,
                    high=(v + b * weights) * points,
                    known=v * points,
                    width=(b - a) * weights * points,
                    rankEligible=False,
                )
            )
        tally = defaultdict(Counter)
        for x, y in combinations(audit.GROUPS, 2):
            v, left = by[x]
            u, right = by[y]
            # Same matched reference in both contrasts. A third, independent
            # replacement must not be subtracted or added here.
            confirmed = (v - u) * points
            before = None
            for scope in RULES:
                minus, plus = changes(left, right, scope)
                lo = confirmed + minus * weights * points
                hi = confirmed + plus * weights * points
                require(
                    lo <= confirmed <= hi
                    and (before is None or before[0] <= lo <= hi <= before[1]),
                    "non-nested control",
                )
                before = lo, hi
                status = locate(lo, hi)
                tally[scope][status] += 1
                tally[scope]["reverse"] += int(lo < 0 < hi)
                comparisons.append(
                    dict(
                        **prefix,
                        left=x,
                        right=y,
                        link=scope,
                        base=confirmed,
                        minus=minus,
                        plus=plus,
                        low=lo,
                        high=hi,
                        status=status,
                        rankEligible=False,
                    )
                )
        for k, t in tally.items():
            require(
                t["higher"] + t["lower"] + t["level"] + t["open"] == 15, "missing pair"
            )
            condensed.append(
                dict(
                    **prefix,
                    link=k,
                    open=t["open"],
                    reverse=t["reverse"],
                    fixed=t["higher"] + t["lower"],
                    rankEligible=False,
                )
            )
    return {"exposure": actors, "pairs": comparisons, "summary": condensed}


def meta():
    return {
        "inputs": {
            str(p.relative_to(BASE)): sha(p.read_bytes())
            for p in (
                SCALE,
                audit.PUBLIC / "intervals.csv",
                CASE.PUBLIC / "sensitivity.csv",
                CASE.PUBLIC / CASE.TAPE,
                BASE / "review-scope-20261225/bank.csv",
            )
        },
        "program": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }


def process(folder=PUBLIC, create=False):
    tables = evaluate()
    if create:
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
            "external",
        )
        folder.mkdir()
        records = [save(folder, n, t, compress=n == "pairs") for n, t in tables.items()]
        (folder / "evidence.json").write_bytes(
            encode(meta() | {"tables": records}) + b"\n"
        )
    doc = json.loads((folder / "evidence.json").read_bytes())
    stamps = doc.pop("tables")
    require(doc == meta(), "changed exposure")
    for (k, v), (n, count, h) in zip(tables.items(), stamps, strict=True):
        require(
            n == k + (".csv.gz" if k == "pairs" else ".csv")
            and sha((folder / n).read_bytes()) == h
            and len(v) == count
            and data(folder / n) == [{x: str(m) for x, m in row.items()} for row in v],
            "different comparison",
        )
    return {k: len(v) for k, v in tables.items()}


if __name__ == "__main__":
    print(process(Path(sys.argv[1]), True) if len(sys.argv) > 1 else process())
