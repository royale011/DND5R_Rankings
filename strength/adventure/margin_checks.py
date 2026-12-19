"""Exact party checks. Never count teams, build options or skills as independent dice."""

import csv
from collections import Counter, defaultdict
from fractions import Fraction as F

from . import contribution
from .decision_trials import table
from .field_profiles import require
from .margin_review import classify

SHEETS = (
    "missions/L07",
    "missions/L08",
    "decisions/L07",
    "decisions/L08",
    "horizon/contribution",
    "horizon/roles",
)
HABITS = {
    **contribution.PAIRS,
    "first-coordination": ("fresh-quick", "fresh-compare"),
    "first-reminder": ("fresh-quick", "practised-quick"),
}
WINS = {
    "guardLayout",
    "guardExtra",
    "paidLayout",
    "paidExtra",
    "outerSeen",
    "bothSeen",
    "bothDisabled",
    "watchers",
    "carving",
}
PAIRS = ("mixed", "bard")


def records(paths):
    def rows(name):
        with paths[name].open(encoding="utf-8-sig", newline="") as f:
            yield from csv.DictReader(f)

    def get(r, one, two):
        a, b = F(r[one]), F(r[two])
        require(0 <= a <= 1 and 0 <= b <= 1, "invalid check probability")
        return a, b

    # Verify the early contribution ledger against both original team tables.
    old = rows("horizon/contribution")
    for (level, task, who, variant), cards in contribution.matched():
        require(
            paths[f"decisions/L{level:02}"].resolve()
            == (contribution.BASE / f"L{level:02}.csv").resolve(),
            "not the signed decision sheet",
        )
        for name, (first, last) in HABITS.items():
            pairs = [
                (
                    *get(card, first + "-actor", first + "-ref"),
                    *get(card, last + "-actor", last + "-ref"),
                )
                for card in cards
            ]
            if name in contribution.PAIRS:
                entry = next(old)
                require(
                    (
                        int(entry["level"]),
                        entry["task"],
                        entry["key"],
                        entry["variant"],
                        entry["decision"],
                    )
                    == (level, task, who, variant, name),
                    "shifted contributions",
                )
                a, b, c, d = average(pairs)
                require(
                    [a - b, c - d, c - a, d - b, c - d - a + b]
                    == [
                        F(entry[k])
                        for k in (
                            "initialNet",
                            "laterNet",
                            "partyChange",
                            "refChange",
                            "netChange",
                        )
                    ],
                    "changed contribution",
                )
            yield ("decisions", level, task, who, variant, name), pairs
    require(next(old, None) is None, "excess results")
    for level in (7, 8):
        groups = defaultdict(dict)
        for r in rows(f"missions/L{level:02}"):
            if r["outcome"] not in WINS:
                continue
            key = (r["outcome"], r["key"], r["variant"])
            require(r["owner"] == "team" and r["team"] not in groups[key], "wrong seat")
            groups[key][r["team"]] = r
        for (task, who, variant), teams in sorted(groups.items()):
            require(set(teams) == set(PAIRS), "missing party")
            for name, col, ref in [
                ("help", "withoutHelp", "referenceWithoutHelp"),
                ("expectation", "byModifier", "referenceByModifier"),
            ]:
                data = [
                    (*get(teams[t], col, ref), *get(teams[t], "actual", "reference"))
                    for t in PAIRS
                ]
                yield ("missions", level, task, who, variant, name), data
    groups = defaultdict(dict)
    for r in rows("horizon/roles"):
        case = groups[r["key"], r["variant"]]
        key = r["crowbars"], r["habit"], r["team"]
        require(
            key not in case and F(r["all-actor"]) - F(r["all-ref"]) == F(r["netAll"]),
            "bad assignment",
        )
        case[key] = r
    for (who, variant), case in sorted(groups.items()):
        require(len(case) == 12, "missing joint assignment")
        for task in ("rally", "beam", "kitchen", "all"):

            def value(n, h, t, task=task, case=case):
                return get(case[str(n), h, t], task + "-actor", task + "-ref")

            for n in range(3):
                yield (
                    ("roles", 10, task, who, variant, "coordinate-" + str(n)),
                    [(*value(n, "quick", t), *value(n, "compare", t)) for t in PAIRS],
                )
            for n in (0, 1):
                for h in ("quick", "compare"):
                    yield (
                        (
                            "roles",
                            10,
                            task,
                            who,
                            variant,
                            "add-" + str(n + 1) + "-" + h,
                        ),
                        [(*value(n, h, t), *value(n + 1, h, t)) for t in PAIRS],
                    )


def average(pairs):
    return tuple((a + b) / 2 for a, b in zip(*pairs, strict=True))


def report(paths):
    summary = defaultdict(Counter)
    cases = [
        [
            "source",
            "level",
            "outcome",
            "key",
            "variant",
            "change",
            "team",
            "direction",
            "teamBefore",
            "refBefore",
            "teamAfter",
            "refAfter",
            "teamChange",
            "refChange",
            "netChange",
        ]
    ]
    counts = Counter()
    unique = set()
    flagged = set()
    for key, pairs in records(paths):
        src, level, task, who, variant, action = key
        require(key not in unique, "duplicate check")
        unique.add(key)
        for lineup, values in zip(
            (*PAIRS, "half"), (*pairs, average(pairs)), strict=True
        ):
            a, b, c, d = values
            own = c - a
            ref = d - b
            category = classify((own, own), (ref, ref))
            summary[src, level, task, action, lineup][category] += 1
            if category.startswith("opposite"):
                cases.append([*key, lineup, category, *values, own, ref, own - ref])
                counts[src, lineup] += 1
                if lineup == "half":
                    flagged.add((src, level, task, who, variant))
    labels = [
        "opposite-up",
        "opposite-down",
        "ref-only-up",
        "ref-only-down",
        "aligned",
        "flat-gap",
        "same",
    ]
    totals = [["source", "level", "outcome", "change", "team", "n", *labels]]
    for k, v in sorted(summary.items()):
        require(v.total() == 571 and not set(v) - set(labels), "incomplete class scope")
        totals.append([*k, v.total(), *[v[name] for name in labels]])
    return {
        "conditions": len(unique),
        "reverse": len(cases) - 1,
        "halfUnique": len(flagged),
        "flags": {"/".join(k): v for k, v in sorted(counts.items())},
    }, {"checks.csv": table(totals), "check-opposites.csv": table(cases)}
