"""Paired member outcomes. The cove comparison switches Wizard, not its returning Bard."""

import argparse
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from . import contest_report as old
from . import recovery_run as gate
from . import split_report as split
from . import survival_gate as field
from . import survival_pair as pair
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .stone_days import lines
from .validation import digest, encode

PUBLIC = split.PUBLIC.parent / "survival-pairs-20261214"
LABELS = ["card", "rule", "party", "cohort", "pace", "plan", "comparison", "subset"]
MEASURES = [
    "task",
    "survival",
    "self",
    "allies",
    "together",
    "exit",
    "allOut",
    "uniform10",
    "uniform20",
    "protected10",
    "protected20",
]
TERMS = [k + edge for k in MEASURES for edge in ("Low", "High")]
ENDS = [
    "role",
    "state",
    "outside",
    "taskLo",
    "taskHi",
    "survivalLow",
    "survivalHigh",
    "heals",
    "assist",
    "spent",
    "helped",
    "helpedOutside",
]
PROGRAMS = [
    "survival_gate.py",
    "survival_pair.py",
    "survival_report.py",
    "survival_score.py",
    "ordinary_seat.mjs",
    "recovery_episode.mjs",
]


def gate_rows(index, rows):
    versions = json.loads((gate.PUBLIC / "inputs.json").read_bytes())["base"][
        "versions"
    ]
    actual = {}
    require(
        index["rankEligible"] is False
        and len(rows) == len(field.plan()) * len(field.ARMS),
        "gate extent",
    )
    with TemporaryDirectory() as tmp:
        tracker = sha(field.observer(Path(tmp)).read_bytes())
    reqs = field.plan()
    seen = set()
    for k, g in enumerate(index["batches"]):
        pace, arm = g["pace"], g["arm"]
        requests = [q for q in reqs if q["choice"] == pace]
        size = len(requests)
        chunk = rows[k * size : (k + 1) * size]
        require(
            (pace, arm) not in seen
            and arm in field.ARMS
            and g["base"] == versions[pace]
            and g["observer"] == tracker
            and g["assembly"] == sha((HERE / "survival_gate.py").read_bytes())
            and g["records"] == digest(chunk)
            and g["plan"] == digest(requests)
            and (g["base"] == g["edition"]) == (arm == "cleric"),
            "unsealed batch",
        )
        seen.add((pace, arm))
        for q, r in zip(requests, chunk, strict=True):
            require(
                all(r[key] == q[key] for key in ("choice", "policy", "plan", "seed")),
                "unmatched rescue",
            )
            key = pace, q["policy"], q["seed"], arm
            require(key not in actual, "duplicated gate result")
            actual[key] = pair.mountain(r, arm)
    require(len(seen) == len(versions) * len(field.ARMS), "missing control")
    return actual


def read_cove():
    folder = split.PUBLIC
    manifest = json.loads((folder / "inputs.json").read_bytes())
    series = old.restore(folder)
    batches, _, decision = split.admit(manifest, series)
    require(
        decision == json.loads((folder / "summary.json").read_bytes())["rules"],
        "changed grid decision",
    )
    for mode, rows in batches.items():
        if mode in decision["quarantined"]:
            continue
        for key, value in rows.items():
            if key[0] == "screen" or not key[1] or key[-1]:
                continue
            cohort, wait, plan, delay, seed, _ = key
            left = value[0]
            peer = rows[(*key[:-1], True)][0]
            hold = rows[cohort, wait, "courier", 6, seed, False][0]
            label = (mode, cohort, plan + str(delay), seed)
            yield label, pair.harbor(left), pair.harbor(peer), pair.harbor(hold), len(
                hold["travel"]
            ) == 3


def comparisons(gates):
    for (pace, policy, seed, arm), left in sorted(gates.items()):
        if arm == "reference":
            continue
        batch = 1 if seed < 19351601 else 2
        start = ("1E", "existing-map", "Cleric", str(batch), pace, policy)
        if arm == "cleric":
            yield (*start, "reference"), seed, left, gates[
                pace, policy, seed, "reference"
            ], ()
            removed = gates[pace, policy, seed, "withoutHealing"]
            common = left.witnessed and left.witnessed == removed.witnessed
            yield (*start, "withoutHealing"), seed, left, removed, (
                ("sameView",) if common else ()
            )
        if policy == "volunteer":
            yield (*start, "earlier-" + arm), seed, left, gates[
                pace, "prior", seed, arm
            ], ()
    for (rule, label, plan, seed), x, y, z, divided in read_cove():
        tag = ("2D", rule, "Wizard", label, "team", plan)
        yield (*tag, "reference"), seed, x, y, ()
        if plan != "courier6":
            require(x.witnessed == z.witnessed, "used different visible return")
            yield (*tag, "courier"), seed, x, z, (("split",) if divided else ())


def counts(xs):
    return [
        *[round(float(sum(x.living()[i] for x in xs) / len(xs)), 6) for i in range(2)],
        sum(x.codes.count("D") for x in xs),
        sum(x.codes.count("U") + x.codes.count("S") for x in xs),
        sum(x.outside.count(True) for x in xs),
        sum(all(x.outside) for x in xs),
        sum(x.task[0] == 100 for x in xs),
        sum(x.task[0] != x.task[1] for x in xs),
        sum(x.healed for x in xs),
        sum(x.assists for x in xs),
        sum(x.spent for x in xs),
        sum(len(x.patient) for x in xs),
        sum(
            sum(x.outside[pair.NAMES.index(id0)] is True for id0 in x.patient)
            for x in xs
        ),
    ]


def render(index, raw):
    rows = gate_rows(index, raw)
    pair.gate.verify()
    custody = [
        [
            "source",
            "row",
            "pace",
            "plan",
            "condition",
            "seed",
            "at",
            "reason",
            "observedAlive",
            "outside",
            "held",
            "outsideHelp",
            "survivalLow",
            "survivalHigh",
            "taskHalvesLow",
            "taskHalvesHigh",
        ]
    ]
    for source in ("scenes", "outcomes", "network"):
        for i, r in enumerate(gate.read(gate.PUBLIC / (source + ".jsonl"))):
            custody.append([source, i, *pair.custody(r)])
    data = defaultdict(list)
    cases = [
        [
            *LABELS[:-1],
            "seed",
            "extraGroup",
            *["left" + n[0].upper() + n[1:] for n in ENDS],
            *["right" + n[0].upper() + n[1:] for n in ENDS],
            *TERMS,
        ]
    ]
    for tag, seed, x, y, more in comparisons(rows):
        net = pair.measures(tag[0], x, y)
        values = [v for k in MEASURES for v in net[k]]
        cases.append(
            [*tag, seed, "+".join(more), *x.endpoints(), *y.endpoints(), *values]
        )
        for sub in ("all", *more):
            data[*tag, sub].append((x, y, values))
    metrics = [
        "SurvivalLow",
        "SurvivalHigh",
        "Dead",
        "Unresolved",
        "Outside",
        "AllOutside",
        "Completed",
        "OpenTask",
        "Heals",
        "Assists",
        "Spent",
        "Helped",
        "HelpedOut",
    ]
    summary = [
        [
            *LABELS,
            "pairs",
            *["left" + n for n in metrics],
            *["right" + n for n in metrics],
            "moreOutside",
            "lessOutside",
            "deathsUp",
            "deathsDown",
            *TERMS,
        ]
    ]
    for tag, obs in sorted(data.items()):
        a, b, v = zip(*obs, strict=True)
        n = len(a)
        require(n > 0, "empty group")
        avg = [round(float(sum(values, F()) / n), 6) for values in zip(*v, strict=True)]
        moves = [x.outside.count(True) - y.outside.count(True) for x, y, _ in obs]
        deaths = [x.codes.count("D") - y.codes.count("D") for x, y, _ in obs]
        summary.append(
            [
                *tag,
                n,
                *counts(a),
                *counts(b),
                sum(v > 0 for v in moves),
                sum(v < 0 for v in moves),
                sum(v > 0 for v in deaths),
                sum(v < 0 for v in deaths),
                *avg,
            ]
        )
    manifest = {
        "rankEligible": False,
        "inputs": digest(index),
        "gateRuns": len(raw),
        "custodyReadings": len(custody) - 1,
        "earlierGate": sha((gate.PUBLIC / "summary.json").read_bytes()),
        "cases": len(cases) - 1,
        "cohorts": len(summary) - 1,
        "cove": sha((split.PUBLIC / "summary.json").read_bytes()),
        "programs": {p: sha((HERE / p).read_bytes()) for p in PROGRAMS},
    }
    return {
        "inputs.json": encode(index),
        "gate.jsonl": lines(raw),
        "custody.csv": table(custody),
        "cases.csv": table(cases),
        "groups.csv": table(summary),
        "summary.json": encode(manifest),
    }


def verify(folder=PUBLIC):
    result = render(
        json.loads((folder / "inputs.json").read_bytes()),
        gate.read(folder / "gate.jsonl"),
    )
    require(
        {p.name for p in folder.iterdir()} == set(result)
        and all(data == (folder / k).read_bytes() for k, data in result.items()),
        "different paired readings",
    )
    return json.loads(result["summary.json"])


def generate(work, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "fresh external output",
    )
    index = json.loads((work / "gate.json").read_bytes())
    raw = []
    for g in index["batches"]:
        raw += gate.read(work / (g["pace"] + "-" + g["arm"] + ".jsonl"))
    for k, data in render(index, raw).items():
        write(out / k, data)
    return verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2, metavar=("WORK", "OUT"))
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    print(report["gateRuns"], report["cases"], report["cohorts"])
