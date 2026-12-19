"""Sensitivity tables only. No writes to official scoring, policy selection or inputs."""

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import survival_census as old
from . import survival_score as life
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

CLASSES = ("Cleric", "Paladin", "Wizard", "Fighter", "Barbarian")
SHARES = (5, 10, 15)
UNTOUCHED = life.EXIT_INCLUDED | {"2C", "3C", "4B"}
TRIAL = frozenset(life.CARDS) - UNTOUCHED
PUBLIC = old.PUBLIC.parent / "life-trial-20261217"
INPUT = (
    "f2bf1b455d6a721707006a34b62694fc0298d98a54ad21b6b12b7684e53942d8",
    "9244f1b5259f203881f5ab57c6a445675f798d78bb01d316b64a3facd7ca217f",
)
MEASURES = ("self", "allies", "survival", "together")
FIELDS = ("task", "self", "allies", "survival", "together", "w05", "w10", "w15")


def mix(day, task, living, pct):
    require(day in life.CARDS and type(pct) is int and pct in SHARES, "unknown trial")
    require(all(-100 <= a <= b <= 100 for a, b in (task, living)), "bad interval")
    w = F(pct if day in TRIAL else 0, 100)
    return tuple((1 - w) * a + w * b for a, b in zip(task, living, strict=True))


def outcome(day, task, states):
    """Per-side or paired difference, computed before pooling across days."""
    check = tuple(
        (a + 3 * b) / 4 for a, b in zip(states["self"], states["allies"], strict=True)
    )
    require(check == states["survival"], "survival components do not add up")
    return (
        task,
        *(states[m] for m in MEASURES),
        *(mix(day, task, states["survival"], w) for w in SHARES),
    )


def difference(left, right):
    return tuple(life.compare(a, b) for a, b in zip(left, right, strict=True))


def mean(rows):
    require(rows, "empty group")
    return tuple(
        tuple(sum(values, F()) / len(rows) for values in zip(*field, strict=True))
        for field in zip(*rows, strict=True)
    )


def show(row):
    return [round(float(n), 6) for item in row for n in item]


def labels():
    return [k + s for k in FIELDS for s in ("Low", "High")]


def side(day, row):
    task, living = old.checked_side(row)
    n = old.N
    up, dead = row[3:5]
    own, lost, whole, loss = row[8:12]
    return outcome(
        day,
        (task, task),
        {
            "self": life.bounds(own, n - own - lost, n),
            "allies": life.bounds(up - own, 3 * n - up + own - dead + lost, 3 * n),
            "survival": living,
            "together": life.bounds(whole, n - whole - loss, n),
        },
    )


def baseline():
    """The frozen screen reports HP at stop. Its bounds are not later rescue evidence."""
    root = old.PUBLIC

    def read(name):
        return list(
            map(json.loads, (root / (name + ".jsonl")).read_bytes().splitlines())
        )

    records, states = read("profiles"), read("terminal")
    meta = json.loads((root / "summary.json").read_bytes())
    require(
        (digest(records), digest(states)) == INPUT == (meta["cases"], meta["states"])
        and old.N == meta["samples"] == 32
        and meta["rankEligible"] is False
        and sha((ROOT / "docs/work-notes/tier-adventure-days/cards.md").read_bytes())
        == old.ORIGINAL,
        "different screen or changed tasks",
    )
    selected = {(x[0], x[2]): x for x in records if x[0] in CLASSES and not x[1]}
    require(
        set(selected) == {(c, i) for c in CLASSES for i in range(1, 21)},
        "missing base level",
    )
    groups = defaultdict(list)
    refs = {}
    for (name, level), row in selected.items():
        tier = 1 + (level >= 5) + (level >= 11) + (level >= 17)
        keys = row[-1]
        require(len(keys) == 40 and row[4] == 0, "different execution")
        for j in range(20):
            day = life.CARDS[(tier - 1) * 5 + j // 4]
            team = ("mixed", "bard")[j // 2 % 2]
            l, r = keys[2 * j : 2 * j + 2]
            require(
                refs.setdefault((level, j), r) == r,
                "different reference for same opening",
            )
            a, b = side(day, states[l]), side(day, states[r])
            for group, identity in [
                ("card", day),
                ("stage", str(tier)),
                ("levels", "1-20"),
            ]:
                for party in (team, "both"):
                    for arm, res in [
                        ("candidate", a),
                        ("reference", b),
                        ("net", difference(a, b)),
                    ]:
                        groups[group, identity, party, name, arm].append(res)
    out = [["scope", "id", "team", "class", "arm", "runs", *labels()]]
    for key, rows in sorted(groups.items()):
        out.append([*key, len(rows) * old.N, *show(mean(rows))])
    return table(out)


def cross():
    """Earlier native pairs, kept apart by map, roster, policy and cohort."""
    import csv

    path = old.PUBLIC.parent / "survival-pairs-20261214/cases.csv"
    require(
        sha(path.read_bytes())
        == "6b154b88b87ade7a32c5b1a5261bb8fd02390d5072c60cf541a8e6cae64d5357",
        "changed native pairs",
    )
    groups = defaultdict(list)
    names = ("wizard", "cleric", "warlock", "rogue")
    heading = ["card", "rule", "party", "cohort", "pace", "plan", "comparison"]
    seen = set()
    with path.open(encoding="utf-8-sig") as src:
        for r in csv.DictReader(src):
            if r["comparison"] != "reference":
                continue
            card = r["card"]
            require(card in ("1E", "2D"), "unknown native map")
            tag = tuple(r[k] for k in heading)
            require((*tag, r["seed"]) not in seen, "repeat")
            seen.add((*tag, r["seed"]))

            def arm(prefix, r=r, card=card):
                states = life.facts(
                    names, r[prefix + "State"], [None] * 4, r["party"].lower()
                )
                task = tuple(F(r[prefix + "Task" + s]) for s in ("Lo", "Hi"))
                return outcome(card, task, states)

            delta = difference(arm("left"), arm("right"))
            for n, item in zip(FIELDS[:5], delta[:5], strict=True):
                require(
                    all(
                        v == F(r[n + suffix])
                        for v, suffix in zip(item, ("Low", "High"), strict=True)
                    ),
                    "different old net",
                )
            groups[tag].append(delta)
    return table(
        [[*heading, "pairs", *labels()]]
        + [[*k, len(v), *show(mean(v))] for k, v in sorted(groups.items())]
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    args = p.parse_args()
    root = args.out.resolve()
    require(
        not root.exists() and not root.is_relative_to(ROOT),
        "new external workspace needed",
    )
    report = baseline()
    write(root / "screen.csv", report)
    write(
        root / "scope.json",
        encode(
            {
                "rankEligible": False,
                "source": INPUT,
                "classes": CLASSES,
                "stageLevels": [4, 6, 6, 4],
                "trialDays": sorted(TRIAL),
                "withdrawal": sorted(life.EXIT_INCLUDED),
                "noDamage": ["2C", "3C", "4B"],
                "testPercent": SHARES,
                "pairsPerClass": 20 * 20 * old.N,
                "status": "historical stop only",
                "csv": sha(report),
            }
        ),
    )


if __name__ == "__main__":
    main()
