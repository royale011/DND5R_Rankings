"""Reproduce conditional passage, actual consequences and substitute differences. No scoring authority."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import exit_audit as audit
from . import exit_evidence as bank
from . import exit_trials as trials
from . import survival_score as scores
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, encode, sha, write
from .validation import digest

FILES = (
    "exit_trials.py",
    "exit_replay.mjs",
    "exit_orders.mjs",
    "exit_audit.py",
    "exit_evidence.py",
    "exit_report.py",
    "aftermath_audit.py",
    "aftermath_scores.py",
    "survival_score.py",
)
HEAD = ["cohort", "layout", "care", "secondSeat"]
ENDPOINTS = (
    "disabled",
    "crossed",
    "joint",
    "secureInTime",
    "allSafe",
    "deaths",
    "unresolved",
    "mageStopped",
    "dispel",
    "repeat",
    "countered",
    "extraFourth",
    "extraFifth",
    "spent9",
    "lateCare",
    "afterDeadline",
    "exitHit",
)
COMPARISONS = (
    ("early", "base"),
    ("base", "conserve"),
    ("base", "advance"),
    ("hold", "signal"),
    ("hold", "insist"),
    ("advance", "hold"),
    ("base", "joint"),
    ("conserve", "joint"),
)


def result(branch, s):
    r = branch["observation"]
    debits = [x for x in r["paid"] if x[1] in audit.field.NAMES]
    paid = {x[0] for x in debits}
    first = None
    for i, act in enumerate(r["orders"]):
        if any(c["actionId"] == act[2] and c["success"] for c in r["checks"]):
            first = i
            break
    dispels = [
        i
        for i, act in enumerate(r["orders"])
        if act[3] == "dispel-pillar" and act[2] in paid
    ]
    values = [
        s["disabled"],
        s["onTime"],
        s["disabledAndOnTime"],
        s["aliveOnTime"],
        s["partySafe"],
        s["dead"],
        s["unresolved"],
        s["mageStopped"],
        len(dispels),
        sum(first is not None and n > first for n in dispels),
        sum(v[2] == "countered" for v in r["reactions"]),
        *[
            sum(a[0] == n and a[3] == "dispel-pillar" for a in r["orders"])
            for n in (3, 4)
        ],
        sum(x[3] == 9 for x in debits),
        sum(
            e["type"] in ("aid-heal", "aid-check", "aid-lift") and e["round"] >= 5
            for e in r["events"]
        ),
        sum(x[2] >= 30 for x in debits),
        sum(
            e["type"] == "opportunity-attack" and e["roll"]["hit"] for e in r["events"]
        ),
    ]
    return dict(zip(ENDPOINTS, values, strict=True))


def compare(q, branch):
    audit.paired_openings(branch)
    current = {}
    for name, row in branch.items():
        codes, stats, grade = audit.check_branch(q, name, row)
        current[name] = (result(row, stats), codes, grade["survival"])
    audit.evidence(branch)
    return current


def trace(row):
    a, b = audit.flags(row)
    return "B" if a and b else "S" if a else "X" if b else "-"


def mean(rows):
    return [round(float(sum(x, F()) / len(rows)), 6) for x in zip(*rows, strict=True)]


def render(items):
    history = bank.prior()
    basis = trials.programs()
    archive = bank.Archive()
    aggregate = defaultdict(Counter)
    cuts = defaultdict(Counter)
    differences = defaultdict(Counter)
    roster = {}
    resources = Counter()
    cases = [
        [
            *HEAD,
            "seed",
            "plan",
            "terminal",
            *ENDPOINTS,
            "survivalLow",
            "survivalHigh",
            "lastArrival",
            "end",
            "audit",
        ]
    ]
    opportunities = []
    earnings = defaultdict(list)
    digests = []
    for q, item in zip(trials.requests(), items, strict=True):
        digests.append(trials.validate_job(q, item, basis[trials.address(q)]))
        branches = item["result"]
        if q["cohort"] == "original":
            old = digest({k: v for k, v in q.items() if k not in ("cohort", "blocked")})
            require(
                history.pop(old) == branches["base"]["observation"],
                "failed to recover the prior branch",
            )
        archive.add(item)
        scores0 = compare(q, branches)
        label = (
            q["cohort"],
            q["layout"],
            q["plan"],
            "Ref" if q["control"] else "Cleric",
        )
        seed = q["seed"]
        for name, (record, codes, life) in scores0.items():
            tag = (*label, name)
            aggregate[tag].update(record)
            aggregate[tag]["runs"] += 1
            earnings[tag].append(life)
            r = branches[name]["observation"]
            roster[*label, name, seed] = (record, life)
            last = (
                max(a["at"] for a in r["withdrawal"]["arrivals"])
                if record["crossed"]
                else None
            )
            cases.append(
                [
                    *label,
                    seed,
                    name,
                    codes,
                    *[int(record[k]) for k in ENDPOINTS],
                    *life,
                    last,
                    r["now"],
                    r["tape"],
                ]
            )
            for uid, actor, t, rank, spell in r["paid"]:
                if actor in audit.field.NAMES:
                    resources[
                        *tag, actor, spell, rank, "before" if t < 30 else "later"
                    ] += 1
        values = audit.tradeoffs(branches)
        cuts[label].update(values)
        cuts[label]["runs"] += 1
        fourth, fifth = audit.evidence(branches)
        if not opportunities:
            opportunities.append(
                [
                    *HEAD,
                    "seed",
                    *trials.NAMES,
                    *values,
                    "fourthActor",
                    "afterPayment",
                    "fifthActor",
                    "beforePayment",
                ]
            )
        opportunities.append(
            [
                *label,
                seed,
                *[trace(branches[k]) for k in trials.NAMES],
                *map(int, values.values()),
                fourth["id"] if fourth else None,
                fourth["post"]["checksum"] if fourth else None,
                fifth["id"] if fifth else None,
                fifth["pre"] if fifth else None,
            ]
        )
        for x, y in COMPARISONS:
            c = differences[*label, x, y]
            a, b = [scores0[i][0] for i in (x, y)]
            c["runs"] += 1
            for k in ("joint", "crossed", "disabled", "allSafe"):
                c[k + "Gained"] += b[k] and not a[k]
                c[k + "Lost"] += a[k] and not b[k]
            c["otherRouteOnly"] += (
                a["crossed"]
                and not a["disabled"]
                and b["disabled"]
                and not b["crossed"]
            )
            for k in ("dispel", "repeat", "spent9", "deaths", "lateCare"):
                c[k + "Difference"] += b[k] - a[k]
    require(not history, "missing controls")

    def counts(groups, labels):
        names = list(next(iter(groups.values())).keys())
        return table(
            [
                [*labels, *names],
                *[
                    [*key, *[int(c[n]) for n in names]]
                    for key, c in sorted(groups.items())
                ],
            ]
        )

    groups = [[*HEAD, "plan", "runs", *ENDPOINTS, "survivalLow", "survivalHigh"]]
    for k, z in sorted(aggregate.items()):
        groups.append(
            [*k, z["runs"], *[int(z[n]) for n in ENDPOINTS], *mean(earnings[k])]
        )
    net = defaultdict(list)
    for (cohort, layout, care, seat, method, seed), (a, life) in sorted(roster.items()):
        if seat != "Cleric":
            continue
        b, other = roster[cohort, layout, care, "Ref", method, seed]
        net[cohort, layout, care, method].append(
            [
                *[
                    100 * (a[k] - b[k])
                    for k in ("disabled", "crossed", "joint", "allSafe")
                ],
                *scores.compare(life, other),
            ]
        )
    delta = [
        [
            "cohort",
            "layout",
            "care",
            "plan",
            "pairs",
            "disabledPP",
            "crossedPP",
            "jointPP",
            "allSafePP",
            "survivalLow",
            "survivalHigh",
        ]
    ]
    for k, z in sorted(net.items()):
        delta.append([*k, len(z), *mean(z)])
    data = {
        **archive.files(),
        "cases.csv": table(cases),
        "groups.csv": table(groups),
        "witnesses.csv": table(opportunities),
        "pairs.csv": counts(cuts, HEAD),
        "changes.csv": counts(differences, [*HEAD, "from", "to"]),
        "resources.csv": table(
            [
                [*HEAD, "plan", "actor", "spell", "rank", "when", "payments"],
                *[[*k, n] for k, n in sorted(resources.items())],
            ]
        ),
        "net.csv": table(delta),
        "inputs.json": encode(trials.contract()),
    }
    meta = {
        "rankEligible": False,
        "replays": len(cases) - 1,
        "openings": len(opportunities) - 1,
        "rosterPairs": sum(map(len, net.values())),
        "oldControls": 512,
        "inputs": digest(digests),
        "sources": {n: sha((HERE / n).read_bytes()) for n in FILES},
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode()
    return data


def verify(where=bank.PUBLIC):
    result = render(bank.restore(where))
    require(
        {f.name for f in where.iterdir()} == set(result)
        and all((where / n).read_bytes() == v for n, v in result.items()),
        "changed report",
    )
    return json.loads(result["summary.json"])


def generate(work, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "fresh external output required",
    )
    for k, v in render(bank.raw(work)).items():
        write(out / k, v)
    return verify(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", type=Path, nargs=2, metavar=("RUN", "REPORT"))
    args = parser.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    print(report["openings"], report["replays"], report["rosterPairs"])
