"""Separate survival tables. No aggregation with mission grades, weights or rankings."""

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import aftermath_evidence as proof
from . import aftermath_scores as scores
from . import survival_census as previous
from . import survival_score as scale
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

PUBLIC = proof.PUBLIC
TERMS = scores.TERMS
VALUES = [key + part for key in TERMS for part in ("Low", "High")]
PROGRAMS = tuple(
    sorted(p.name for p in HERE.glob("aftermath_*") if p.suffix in (".py", ".mjs"))
) + ("survival_score.py", "grid_policy.py", "ordinary_seat.mjs")
LABELS = ["rule", "setting", "order", "secondSeat"]
NAMES = {"2A": "town", "4D": "workshop", "4A": "ice"}


def rounded(x):
    return round(float(x), 6)


def average(rows):
    require(rows, "empty comparison")
    return [rounded(sum(col, F()) / len(rows)) for col in zip(*rows, strict=True)]


def flat(scores):
    return [n for k in TERMS for n in scores[k]]


def day_tables(day, packs, decision):
    groups = defaultdict(list)
    controls = defaultdict(list)
    cases = []
    costs = []
    pairs = []
    names = None
    for mode, pack in packs.items():
        if mode in decision["quarantined"]:
            continue
        traced = {k: scores.observation(r["request"], r) for k, r in pack.items()}
        for k, (code, hits, grade) in sorted(traced.items()):
            _, setting, policy, _control, seed = k
            r = pack[k]
            if names is None:
                names = list(hits)
            require(list(hits) == names, "different outcome definition")
            labels = mode, setting, policy, r["end"][1][1]
            cases.append(
                [
                    *labels,
                    seed,
                    r["now"],
                    r["round"],
                    r["stop"],
                    code,
                    *hits.values(),
                    *flat(grade),
                    r["tape"],
                ]
            )
            groups[labels].append((hits, flat(grade)))
            for op in r["events"]:
                kind = (
                    op.get("kind")
                    if day == "4A"
                    else op.get("type") if day == "4D" else op["action"]
                )
                if kind not in (
                    "after-heal",
                    "after-check",
                    "pc-heal",
                    "mass-heal-portion",
                    "aid-lift",
                    "aid-check",
                    "aid-heal",
                    "aid-set-down",
                    "set-down",
                    "Spare the Dying",
                    "Cure Wounds",
                    "Healing Word",
                ):
                    continue
                who = op.get("actorId", op.get("id"))
                target = op.get("target", op.get("patient"))
                costs.append(
                    [
                        *labels,
                        seed,
                        op.get("at"),
                        op.get("round"),
                        who,
                        target,
                        kind,
                        op.get("spell"),
                        op.get("rank"),
                        op.get("success"),
                        op.get("restored", op.get("healed")),
                        op.get("weight"),
                        op.get("capacity"),
                        op.get("reason", op.get("why")),
                        op.get("room"),
                    ]
                )
            for comparison, other in scores.comparisons(*k):
                rival, _counts, ref = traced[other]
                require(
                    other[-1] == seed and (comparison == "reference") == other[3],
                    "different baseline",
                )
                require(
                    pack[k]["begin"]["team"][:1] + pack[k]["begin"]["team"][2:]
                    == pack[other]["begin"]["team"][:1]
                    + pack[other]["begin"]["team"][2:],
                    "teammate changed",
                )
                delta = {
                    name: scale.compare(value, ref[name])
                    for name, value in grade.items()
                }
                prefix = (mode, setting, policy, comparison)
                pairs.append([*prefix, seed, code, rival, *flat(delta)])
                controls[prefix].append(flat(delta))
    require(names, "no complete grid")
    group = [[*LABELS, "runs", *names, *VALUES]]
    for key, items in sorted(groups.items()):
        group.append(
            [
                *key,
                len(items),
                *[sum(c[k] for c, v in items) for k in names],
                *average([v for c, v in items]),
            ]
        )
    versus = [*LABELS[:3], "comparison"]
    comparisons = [[*versus, "pairs", *VALUES]]
    for k, items in sorted(controls.items()):
        comparisons.append([*k, len(items), *average(items)])
    return {
        "cases.csv": table(
            [
                [
                    *LABELS,
                    "seed",
                    "at",
                    "round",
                    "stop",
                    "terminal",
                    *names,
                    *VALUES,
                    "log",
                ],
                *cases,
            ]
        ),
        "assistance.csv": table(
            [
                [
                    *LABELS,
                    "seed",
                    "at",
                    "round",
                    "helper",
                    "patient",
                    "kind",
                    "spell",
                    "rank",
                    "success",
                    "restored",
                    "weight",
                    "capacity",
                    "release",
                    "location",
                ],
                *costs,
            ]
        ),
        "groups.csv": table(group),
        "paired.csv": table([[*versus, "seed", "team", "peer", *VALUES], *pairs]),
        "net.csv": table(comparisons),
    }, len(pairs)


def day_result(label, rows, hist):
    day = label["day"]
    packs, decision = proof.accept(day, label, rows, hist)
    output, pairs = day_tables(day, packs, decision)
    paths, events = proof.encode_rows(rows)
    output.update(
        {
            "input.json": encode([label, hist]),
            "trials.jsonl": paths,
            "events.jsonl": events,
        }
    )
    checks = {
        mode: {
            "ranges": sum(x[-1] for x in doc["ranges"]),
            "steps": sum(x[-1] for x in doc["steps"]),
        }
        for mode, doc in hist.items()
    }
    return {day + "-" + name: val for name, val in output.items()}, {
        "runs": len(rows),
        "comparisons": pairs,
        "geometry": checks,
        "ruling": decision,
    }


def roster_table():
    # The original broad screen says nothing about actual withdrawals.
    # Keep it separate from the three new, locally resolved adventures.
    root = previous.PUBLIC
    head = json.loads((root / "summary.json").read_bytes())
    read = lambda n: list(
        map(json.loads, (root / (n + ".jsonl")).read_bytes().splitlines())
    )
    profiles, states = read("profiles"), read("terminal")
    require(
        digest(profiles) == head["cases"]
        and digest(states) == head["states"]
        and head["rankEligible"] is False
        and head["samples"] == previous.N,
        "different previous roster",
    )
    for row in states:
        previous.checked_side(row)
    groups = defaultdict(lambda: [[0] * 6 for _ in range(2)])
    seen = set()
    for name, variant, level, _, _, _, _, _, keys in profiles:
        require(
            (name, variant, level) not in seen
            and len(keys) == 40
            and all(type(t) is int and 0 <= t < len(states) for t in keys),
            "truncated route",
        )
        seen.add((name, variant, level))
        tier = 1 + (level >= 5) + (level >= 11) + (level >= 17)
        for i, key in enumerate(keys):
            t = states[key]
            arm = groups[name, variant, tier, ("mixed", "bard")[i // 4 % 2]][i % 2]
            for j, k in enumerate((3, 4, 8, 9, 10, 11)):
                arm[j] += t[k]

    def metrics(counts, n):
        up, dead, first, lost, allUp, anyDead = counts
        return (
            scale.bounds(up, 4 * n - up - dead, 4 * n),
            scale.bounds(first, n - first - lost, n),
            scale.bounds(up - first, 3 * n - up + first - dead + lost, 3 * n),
            scale.bounds(allUp, n - allUp - anyDead, n),
        )

    results = [
        [
            "identity",
            "variant",
            "tier",
            "team",
            "pairs",
            *[
                arm + metric + edge
                for arm in ("candidate", "reference", "net")
                for metric in ("Team", "Self", "Allies", "Together")
                for edge in ("Low", "High")
            ],
        ]
    ]
    counts = defaultdict(int)
    for name, var, level in seen:
        counts[name, var, 1 + (level >= 5) + (level >= 11) + (level >= 17)] += 1
    for (name, var, lv, team), (a, b) in sorted(groups.items()):
        n = counts[name, var, lv] * 10 * previous.N
        x, y = metrics(a, n), metrics(b, n)
        delta = [scale.compare(l, r) for l, r in zip(x, y, strict=True)]
        results.append(
            [
                name,
                var,
                lv,
                team,
                n,
                *[rounded(u) for q in (x, y, delta) for v in q for u in v],
            ]
        )
    require(
        len(counts) == head["stages"]
        and len(results) == 2 * head["stages"] + 1
        and sum(v[4] for v in results[1:]) == head["pairs"],
        "incomplete coverage",
    )
    return table(results)


def render(source):
    files = {}
    meta = {}
    for day in proof.DAYS:
        label, rows, hist = source(day)
        require(label["day"] == day, "wrong day")
        outputs, info = day_result(label, rows, hist)
        files.update(outputs)
        meta[day] = info
    files["prior-observations.csv"] = roster_table()
    report = {
        "rankEligible": False,
        "days": meta,
        "programs": {k: sha((HERE / k).read_bytes()) for k in PROGRAMS},
        "priorObservations": sha((previous.PUBLIC / "summary.json").read_bytes()),
        "files": {k: sha(v) for k, v in files.items()},
    }
    files["summary.json"] = (
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    ).encode()
    return files


def verify(folder=PUBLIC):
    def source(day):
        label, hist = json.loads((folder / (day + "-input.json")).read_bytes())
        return label, proof.decode_rows(folder, day), hist

    data = render(source)
    require(
        {x.name for x in folder.iterdir()} == set(data)
        and all((folder / k).read_bytes() == v for k, v in data.items()),
        "edited campaign tables",
    )
    return json.loads(data["summary.json"])


def generate(work, out):
    def source(day):
        label, rows = proof.load_day(work, day)
        hist = proof.condense(day, rows)
        return label, rows, hist

    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "external generation only",
    )
    for name, data in render(source).items():
        write(out / name, data)
    return verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2, metavar=("WORK", "REPORT"))
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    for name, row in report["days"].items():
        print(name, row["runs"], row["comparisons"], row["ruling"])
