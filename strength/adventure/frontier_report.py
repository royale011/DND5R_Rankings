"""Descriptive frontiers for 4D. Only fixed regular behaviour is primary."""

import argparse
import json
from collections import defaultdict
from itertools import product
from pathlib import Path

from . import frontier_evidence as evidence
from . import frontier_explain as explain
from . import frontier_trials as trial
from . import pareto
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

BLOCKS = ("calibration", "first", "second", "confirmation")
SEATS = ("Cleric", "Ref")
MENU = tuple("/".join(x) for x in trial.ORDERS)
PRIMARY = "/".join(trial.PRIMARY)
PREFERENCE = tuple(
    f"{p}/{s}"
    for p, s in product(("respond", "appointment"), ("regular", "cautious", "bold"))
)
MEASURES = ("actual", "ability")
METRICS = ("actual", "ability", "safe", "dead", "work", "mage", "crossed", "access")
BASE = ("enemy", "layout")
SOURCES = (
    "pareto.py",
    "frontier_explain.py",
    "frontier_evidence.py",
    "frontier_report.py",
    "passage_score.py",
    "passage_audit.py",
    "aftermath_scores.py",
    "table_report.py",
    "table_cause.py",
    "passage_trials.py",
    "passage_targets.json",
)


def score_row(team, measure):
    require(
        team and all(not row["pending"] for row in team),
        "unresolved safety cannot enter point estimate",
    )
    schema = [(n, rank, count) for n, rank, count, used in team[0]["slots"]]
    require(
        all(
            [(n, rank, count) for n, rank, count, used in row["slots"]] == schema
            for row in team
        ),
        "incompatible budget",
    )
    return pareto.Point(
        len(team),
        sum(x[measure] for x in team),
        sum(x["safe"] for x in team),
        sum(x["dead"] for x in team),
        tuple(sum(row["slots"][i][-1] for row in team) for i in range(len(schema))),
    )


def stats(a, b, metric):
    scale = {"actual": 0.5, "ability": 0.5, "safe": 100}[metric]
    diffs = tuple((x[metric] - y[metric]) * scale for x, y in zip(a, b, strict=True))
    return [
        sum(diffs) / len(diffs),
        *pareto.paired_band(diffs),
        sum(v > 0 for v in diffs),
        diffs.count(0),
        sum(v < 0 for v in diffs),
    ]


def bundles(group):
    require(set(group) == set(MENU), "missing choices")
    openings = tuple(sorted(group[PRIMARY]))
    require(
        openings and all(tuple(sorted(arm)) == openings for arm in group.values()),
        "unpaired seeds",
    )
    return {plan: [group[plan][seed] for seed in openings] for plan in MENU}


def evaluate(records):
    all_rows = defaultdict(lambda: defaultdict(dict))
    ledger = evidence.Ledger()
    cases = [
        [
            *BASE,
            "block",
            "seed",
            "seat",
            "order",
            "inclination",
            "role",
            "crew",
            "seconds",
            "pending",
            *METRICS,
            "slots",
            "audit",
        ]
    ]
    history, programs = evidence.historical()
    signatures = []
    for q, item in zip(trial.inputs(), records, strict=True):
        signatures.append(trial.validate(q, item, programs[q["enemy"], q["control"]]))
        ledger.add(item)
        entry = None
        for (name, style), branches in zip(trial.ORDERS, item["result"], strict=True):
            if style == "regular":
                evidence.confirm_past(q, name, branches, history)
            a = branches["main"]["observation"]["begin"]
            require(entry is None or entry == a, "changed start")
            entry = a
            x = evidence.assess(q, name, style, **branches)
            require(q["blocked"] or x["pending"] == 0, "unresolved primary result")
            seat = SEATS[int(q["control"])]
            label = (q["enemy"], q["layout"], q["block"], seat)
            plan = f"{name}/{style}"
            arm = all_rows[label][plan]
            require(q["seed"] not in arm, "duplicate")
            arm[q["seed"]] = x
            use = (
                "control"
                if q["blocked"]
                else ("primary" if plan == PRIMARY else "comparison")
            )
            paid = "|".join(f"{n}.{k}x{v}" for n, k, _, v in x["slots"] if v)
            cases.append(
                [
                    *label[:3],
                    q["seed"],
                    seat,
                    name,
                    style,
                    use,
                    x["code"],
                    x["at"],
                    x["pending"],
                    *[
                        (
                            x[k] / 2
                            if k in MEASURES
                            else (
                                None
                                if k == "safe" and x["pending"] and not x["dead"]
                                else x[k]
                            )
                        )
                        for k in METRICS
                    ],
                    paid,
                    x["tape"],
                ]
            )
    require(not history, "missed old baseline")
    require(
        sum(
            len(v)
            for k, group in all_rows.items()
            if k[2] == "blocked"
            for v in group.values()
        )
        == 192,
        "missing blocked controls",
    )
    return ledger, cases, all_rows, signatures


def fmt(v):
    return float(v) if v is not None else None


def tables(data):
    fronts = [
        [
            *BASE,
            "block",
            "seat",
            "policy",
            "axis",
            "n",
            "task",
            "safePct",
            "deaths",
            "onFront",
            "resourceFront",
            "dominatedBy",
            "dominatedWithCostsBy",
            "onBothPanels",
            "dominatedBySameOnBothPanels",
        ]
    ]
    groups = [
        [
            *BASE,
            "block",
            "seat",
            "policy",
            "n",
            "actual",
            "ability",
            "safe",
            "dead",
            "stopped",
            "mage",
            "crossed",
            "access",
        ]
    ]
    costs = [
        [
            *BASE,
            "block",
            "seat",
            "policy",
            "member",
            "rank",
            "availableEach",
            "paid",
            "remaining",
        ]
    ]
    names = ["mean", "low025", "high975", "positive", "tie", "negative"]
    net = [[*BASE, "block", "policy", "role", "pairs", "measure", *names]]
    change = [[*BASE, "seat", "policy", "pairs", "measure", *names]]
    held = [
        [
            *BASE,
            "evaluation",
            "floorOn",
            "floor",
            "Cleric",
            "Ref",
            "ClericStatus",
            "RefStatus",
            "firstCleric",
            "secondCleric",
            "firstRef",
            "secondRef",
            "ClericOutcome",
            "RefOutcome",
            "difference",
            "low025",
            "high975",
        ]
    ]
    for env in product(trial.FOES, ("near", "apart")):
        samples = {}
        points = {}
        edges = {}
        for side in SEATS:
            for block in ("calibration", "first", "second"):
                samples[side, block] = bundles(data[*env, block, side])
            samples[side, "confirmation"] = {
                k: samples[side, "first"][k] + samples[side, "second"][k] for k in MENU
            }
            for block in BLOCKS:
                team = samples[side, block]
                for axis in MEASURES:
                    pt = points[side, block, axis] = {
                        k: score_row(v, axis) for k, v in team.items()
                    }
                    for budget in [False, True]:
                        edges[side, block, axis, budget] = pareto.frontier(pt, budget)
                for k, runs in team.items():
                    point = points[side, block, "actual"][k]
                    groups.append(
                        [
                            *env,
                            block,
                            side,
                            k,
                            len(runs),
                            *[
                                (
                                    sum(r[n] for r in runs) / (2 * len(runs))
                                    if n in MEASURES
                                    else sum(r[n] for r in runs)
                                )
                                for n in METRICS
                            ],
                        ]
                    )
                    for (n, k0, start, _), spend in zip(
                        runs[0]["slots"], point.costs, strict=True
                    ):
                        costs.append(
                            [
                                *env,
                                block,
                                side,
                                k,
                                n,
                                k0,
                                start,
                                spend,
                                start * point.count - spend,
                            ]
                        )
                for k, axis in product(MENU, MEASURES):
                    s = points[side, block, axis][k]
                    a, b = (edges[side, block, axis, c][k] for c in (False, True))
                    test = (
                        []
                        if block != "confirmation"
                        else [
                            set(edges[side, g, axis, False][k])
                            for g in ("first", "second")
                        ]
                    )
                    fronts.append(
                        [
                            *env,
                            block,
                            side,
                            k,
                            axis,
                            s.count,
                            fmt(s.reading("task")),
                            fmt(s.reading("safety")),
                            s.dead,
                            int(not a),
                            int(not b),
                            "|".join(a),
                            "|".join(b),
                            int(not any(test)) if block == "confirmation" else None,
                            (
                                "|".join(sorted(test[0] & test[1]))
                                if block == "confirmation"
                                else None
                            ),
                        ]
                    )
            group = samples[side, "confirmation"]
            for k, metric in product(MENU, (*MEASURES, "safe")):
                if k != PRIMARY:
                    change.append(
                        [
                            *env,
                            side,
                            k,
                            len(group[k]),
                            metric,
                            *stats(group[k], group[PRIMARY], metric),
                        ]
                    )
        for block, policy, metric in product(BLOCKS, MENU, (*MEASURES, "safe")):
            a, b = (samples[side, block][policy] for side in SEATS)
            net.append(
                [
                    *env,
                    block,
                    policy,
                    "primary" if policy == PRIMARY else "comparison",
                    len(a),
                    metric,
                    *stats(a, b, metric),
                ]
            )
        # A descriptive comparison at a common minimum. Fix both policy names
        # on calibration openings; never substitute the best test result.
        for axis in MEASURES:
            for constraint, values in (
                ("safety", trial.LIMITS),
                ("task", trial.TARGETS),
            ):
                for floor in values:
                    pick = []
                    flags = []
                    limits = []
                    means = []
                    outcome = "safety" if constraint == "task" else "task"
                    for side in SEATS:
                        panels = [
                            points[side, key, axis] for key in ("first", "second")
                        ]
                        selected, status = pareto.transfer(
                            points[side, "calibration", axis],
                            panels,
                            constraint,
                            floor,
                            PREFERENCE,
                        )
                        pick.append(selected)
                        flags.append(status)
                        limits.extend(
                            (
                                fmt(panel[selected].reading(constraint))
                                if selected
                                else None
                            )
                            for panel in panels
                        )
                        means.append(
                            fmt(
                                points[side, "confirmation", axis][selected].reading(
                                    outcome
                                )
                            )
                            if selected
                            else None
                        )
                    diff = [None] * 3
                    if flags == ["met", "met"]:
                        v = [
                            samples[s, "confirmation"][k]
                            for s, k in zip(SEATS, pick, strict=True)
                        ]
                        diff = stats(*v, "safe" if outcome == "safety" else axis)[:3]
                    held.append(
                        [
                            *env,
                            axis,
                            constraint,
                            floor,
                            *pick,
                            *flags,
                            *limits,
                            *means,
                            *diff,
                        ]
                    )
    result = {
        k + ".csv": table(v)
        for k, v in {
            "fronts": fronts,
            "groups": groups,
            "net": net,
            "thresholds": held,
            "resources": costs,
            "changes": change,
        }.items()
    }
    result["decomposition.csv"] = explain.compare(data, PRIMARY)
    result["plans.svg"] = explain.diagram(fronts)
    return result


def render(records):
    ledger, cases, data, pins = evaluate(records)
    result = {
        **ledger.files(),
        **tables(data),
        "cases.csv": table(cases),
        "design.json": encode(trial.contract()),
    }
    summary = {
        "rankEligible": False,
        "primary": PRIMARY,
        "records": len(pins),
        "routes": len(cases) - 1,
        "baseline": 640,
        "fingerprints": digest(pins),
        "sources": {k: sha((HERE / k).read_bytes()) for k in SOURCES},
        "files": {k: sha(v) for k, v in result.items()},
    }
    result["summary.json"] = encode(summary)
    return result


def verify(folder=evidence.PUBLIC):
    result = render(evidence.restore(folder))
    require(
        set(result) == {p.name for p in folder.iterdir()}
        and all((folder / n).read_bytes() == v for n, v in result.items()),
        "different frontier",
    )
    return json.loads(result["summary.json"])


def generate(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT),
        "new external report required",
    )
    files = render(evidence.raw(root))
    for n, b in files.items():
        write(out / n, b)
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    p.add_argument("--verify", type=Path, default=evidence.PUBLIC)
    a = p.parse_args()
    x = generate(*a.generate) if a.generate else verify(a.verify)
    print(x["records"], x["routes"], x["baseline"])
