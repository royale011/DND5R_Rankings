"""Audit the two extra movement ablations and their held-out opening blocks."""

import argparse
import json
from fractions import Fraction as F
from pathlib import Path

from . import expedition_review as core
from . import gatehouse_followup as study
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

OUTPUT = core.REPORT
STRATEGIES = ("signal", "queue", "adaptive", "selective")


def tally(paired):
    return {
        "n": len(paired),
        "complete": sum(r["clear"] for r in paired),
        "entry": sum(r["full"] for r in paired),
        "deaths": sum(bool(r["dead"]) for r in paired),
        "offRoad": sum(r["stopped"] == "regroup-at-outer-edge" for r in paired),
        "open": sum(
            len(set(core.limits.halves(r["occupants"], r["dead"], r["clear"]))) > 1
            for r in paired
        ),
        "gaps": sum(bool(r["gaps"]) for r in paired),
    }


def change(a, b):
    pairs = list(zip(a, b, strict=True))
    require(
        all(x["seed"] == y["seed"] and x["choice"] == y["choice"] for x, y in pairs),
        "different paired inputs",
    )
    return {
        "gained": sum(y["clear"] and not x["clear"] for x, y in pairs),
        "lost": sum(x["clear"] and not y["clear"] for x, y in pairs),
        "newDeath": sum(bool(y["dead"]) and not x["dead"] for x, y in pairs),
        "avoidedDeath": sum(bool(x["dead"]) and not y["dead"] for x, y in pairs),
    }


def compare(rows):
    prior, _ = core.run.eligible()
    known = [r["seed"] for r in prior if r["choice"] == "ordinary"]
    fresh = [k + i for k in study.FRESH for i in range(study.BLOCK)]
    require(
        not set(known) & set(fresh) and len(fresh) == len(set(fresh)), "reused samples"
    )
    by = {(x["choice"], x["stage"], x["seed"]): x for x in rows}
    require(
        len(rows) == len(by) == len(STRATEGIES) * (3 * len(known) + 2 * len(fresh)),
        "lost strategy or opening",
    )
    result = {}
    for key, group in [
        ("development", known),
        ("new", fresh),
        ("new1", fresh[: study.BLOCK]),
        ("new2", fresh[study.BLOCK :]),
    ]:
        summary = {}
        for mode in core.run.MODES if key == "development" else ("react", "hurry"):
            data = {k: [by[mode, k, n] for n in group] for k in STRATEGIES}
            summary[mode] = {
                "total": {k: tally(v) for k, v in data.items()},
                "queue": change(data["signal"], data["queue"]),
                "generic": change(data["queue"], data["adaptive"]),
                "selective": change(data["queue"], data["selective"]),
            }
        result[key] = summary
    return result


def patients(rows, observations, excluded):
    targets = {
        (x["stage"], x["choice"], x["seed"]): x
        for x in rows
        if x["stage"] in ("queue", "selective")
        and x["seed"] not in excluded
        and x["stopped"] != "regroup-at-outer-edge"
        and len(set(core.limits.halves(x["occupants"], x["dead"], x["clear"]))) > 1
    }
    require(len(targets) == len(observations), "unmatched remaining stops")
    for x in observations:
        old = targets.pop((x["stage"], x["choice"], x["seed"]))
        require(
            old["prefix"] == x["prefix"] and old["at"] == x["at"],
            "different position or roll",
        )
    result = {}
    for stage in ("queue", "selective"):
        group = [x for x in observations if x["stage"] == stage]
        sick = [p for r in group for p in r["patients"]]
        result[stage] = {
            "stops": len(group),
            "stableMembers": len(sick),
            "noHelper": sum(not x["able"] for x in group),
            "visible": sum(bool(p["options"]) for p in sick),
            "immediateSpell": sum(
                any(a["word"] or a["cure"] for a in p["options"]) for p in sick
            ),
            "lift": sum(any(a["lift"] for a in p["options"]) for p in sick),
            "coLocatedGuard": sum(
                p["zone"] in r["activeGuardZones"] for r in group for p in r["patients"]
            ),
        }
    return result


def measurements(evidence):
    original = core.read(OUTPUT / "gates.jsonl")
    control = [x for x in original if x["stage"] == "signal"] + core.read(
        OUTPUT / "efforts.jsonl"
    )
    rows = control + evidence["extra"]
    result = compare(rows)
    endings = patients(
        rows, evidence["waiting"], evidence["programs"]["queue"]["extra"]
    )
    bounds = {}
    for m in core.run.MODES:
        seeds = {x["seed"] for x in control if x["choice"] == m}
        ref = [
            x
            for x in rows
            if x["choice"] == m and x["seed"] in seeds and x["stage"] == "selective"
        ]
        open_seeds = {r["seed"] for r in ref if r["stopped"] == "regroup-at-outer-edge"}
        bounds[m] = {}
        for k in core.adapt.OPTIONS:
            extended = [
                x
                for x in evidence["continuations"]
                if x["choice"] == m and x["plan"] == k
            ]
            by = {q["seed"]: q["parts"] for q in extended}
            require(
                len(by) == len(extended) and set(by) == open_seeds, "unpaired extension"
            )
            a = []
            for i in range(len(core.MARKS) + 1):
                intervals = [
                    (
                        by[r["seed"]][i]
                        if r["seed"] in by
                        else core.limits.halves(r["occupants"], r["dead"], r["clear"])
                    )
                    for r in ref
                ]
                a.append([str(F(sum(x), 1024)) for x in zip(*intervals, strict=True)])
            bounds[m][k] = a
    return {
        "rankEligible": False,
        "bySample": result,
        "patients": endings,
        "bounds": bounds,
        "journeys": core.aggregate(evidence["continuations"]),
        "checksums": {k: digest(v) for k, v in evidence.items()},
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "gatehouse_replay.mjs",
                "gatehouse_adapt.py",
                "gatehouse_followup.py",
                "gatehouse_results.py",
            )
        },
    }


def collect(work, workers):
    require(not work.is_relative_to(ROOT), "use an external build")
    extra = work / "additional"
    visible = work / "visible"
    paired = json.loads((extra / "paired.json").read_bytes())
    choice = json.loads((visible / "policy.json").read_bytes())
    initial = core.read(extra / "paired.jsonl")
    later = core.read(visible / "policy.jsonl")
    trials = core.read(visible / "trials.jsonl")
    require(
        digest(initial) == paired["checksum"]
        and digest(later) == choice["checksum"]
        and digest(trials) == choice["followup"]
        and paired["extra"] == choice["extra"],
        "changed tests",
    )
    for d, source in [(extra, paired), (visible, choice)]:
        for h in set(source["editions"].values()):
            verify_bundle(d / h, h)
    available = core.supply.study(core.supply.catalog())["plans"]
    options = json.loads((work / "run.json").read_bytes())["policies"]
    baseline = {(x["choice"], x["seed"]): x for x in later}
    extensions = []
    for r in trials:
        o = options[r["plan"]]
        extensions.append(
            core.compact(r, o, available[o["policy"]], baseline[r["choice"], r["seed"]])
        )
    waiting = []
    for stage, src, regs, ref in [
        ("queue", extra, paired, initial),
        ("selective", visible, choice, later),
    ]:
        for mode, addr in regs["editions"].items():
            requests = [
                {"choice": mode, "seed": q["seed"]}
                for q in ref
                if q["choice"] == mode
                and q["stage"] == stage
                and q["seed"] not in regs["extra"]
                and q["stopped"] != "regroup-at-outer-edge"
                and len(set(core.limits.halves(q["occupants"], q["dead"], q["clear"])))
                > 1
            ]
            if not requests:
                continue
            observed = core.run.old.jobs(
                [
                    *core.run.old.NODE,
                    str(HERE / "expedition_patients.mjs"),
                    str(src / addr),
                ],
                requests,
                workers,
                3,
            )
            waiting.extend({"stage": stage, **x} for x in observed)
    examples = [
        x
        for x in later
        if not x["clear"]
        and (
            len(set(core.limits.halves(x["occupants"], x["dead"], x["clear"]))) > 1
            or x["gaps"]
        )
    ]
    return {
        "extra": [core.gate_row(x) for x in [*initial, *later]],
        "continuations": extensions,
        "waiting": waiting,
        "unresolved": examples,
        "programs": {"queue": paired, "selective": choice},
    }


TABLES = ("waiting", "extra", "continuations", "unresolved")


def produce(work, workers=1):
    evidence = collect(work, workers)
    info = measurements(evidence)
    path = work / "comparison"
    for name in TABLES:
        write(path / (name + ".jsonl"), core.run.old.lines(evidence[name]))
    write(path / "programs.json", encode(evidence["programs"]))
    write(
        path / "comparison.json",
        (
            json.dumps(info, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode(),
    )
    return info


def verify(path=OUTPUT):
    data = {n: core.read(path / (n + ".jsonl")) for n in TABLES}
    data["programs"] = json.loads((path / "programs.json").read_bytes())
    report = measurements(data)
    require(
        report == json.loads((path / "comparison.json").read_bytes()),
        "unverified strategy table",
    )
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    report = produce(args.work.resolve(), args.workers) if args.work else verify()
    print(report["bySample"]["new"])
