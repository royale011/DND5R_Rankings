"""Rebuild and rerun the native party observations. Never serves the old ranking driver."""

import argparse
import gzip
import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import day_evidence as days
from . import mission_outcomes as adjudicator
from . import mission_plan as plan
from . import mountain_return_edition, steading_guide_edition
from .live_pilot import ROOT, sha, write
from .mission_outcomes import need
from .validation import digest, encode, verify_bundle


def manifest(day):
    paths = (
        Path(__file__),
        Path(plan.__file__),
        Path(adjudicator.__file__),
        Path(days.__file__),
        Path(plan.steading_reassessment.__file__),
        plan.PROGRAMS[day],
    )
    need(
        sha((ROOT / days.CARD_PATH).read_bytes()) == days.CARD_SHA
        and sha((ROOT / days.PRINT_PATH).read_bytes()) == days.PRINT_SHA,
        "changed task source",
    )
    if day in days.DAYS:
        need(days.printed(day)[1] == {k: Fraction(w) for k, w in plan.WEIGHTS[day].items()}, "wrong weight")
    return {
        "day": day,
        "edition": plan.ADDRESSES[day],
        "card": days.CARD_SHA,
        "printed": days.PRINT_SHA,
        "weights": plan.WEIGHTS[day],
        "program": {p.name: sha(p.read_bytes()) for p in paths},
        "first": plan.BATCHES,
        "each": plan.SIZES[day],
        "conditions": plan.conditions(day),
        "rankEligible": False,
    }


def batch(day, number):
    width = {"3A": 1, "1E": 4, "3D": 6, "4B": 6}[day]
    return plan.design(day)[number * width : (number + 1) * width]


def judge(day, cases, data):
    rows = [json.loads(line) for line in data.splitlines()]
    if day in days.DAYS:
        contract = rows.pop()["contract"]
        need(
            contract["id"] == day
            and contract["criteriaRevision"]["executionBound"] is False
            and (day != "3D" or contract["criteriaRevision"]["id"] == days.printed(day)[0]["criteria"])
            and [(p["id"], Fraction(*p["weight"])) for p in contract["parts"]]
            == [(k, Fraction(w)) for k, w in plan.WEIGHTS[day].items()],
            "different outcome contract",
        )
    out = []
    for (label, seed), raw in zip(cases, rows, strict=True):
        key = {"1E": "world", "3A": "settings"}.get(day, "case")
        need(raw[key] == plan.request(day, label, seed), "mismatched run")
        if day == "1E":
            result = adjudicator.mountain(raw)
        elif day == "3A":
            result = adjudicator.giant(raw)
        else:
            result = adjudicator.encounter(day, raw)
        out.append(dict(day=day, label=label, seed=seed, **result))
    return out


def run_batch(day, work, number):
    cases = batch(day, number)
    need(cases and number >= 0 and not work.is_relative_to(ROOT), "wrong batch")
    selected = [plan.request(day, *case) for case in cases]
    base = work / plan.ADDRESSES[day]
    verify_bundle(base, plan.ADDRESSES[day])
    args = ["node", "--v8-pool-size=1", str(plan.PROGRAMS[day])]
    if day == "3A":
        args.extend([str(base), encode(selected[0]).decode()])
        raw = None
    elif day == "1E":
        args.append(str(base))
        raw = encode(selected)
    else:
        args.extend([day, str(base)])
        raw = encode({"day": day, "cases": selected})
    data = subprocess.check_output(args, input=raw, timeout=840)
    write(work / f"{number}.jsonl.gz", gzip.compress(data, compresslevel=1, mtime=0))
    records = judge(day, cases, data)
    write(work / f"{number}.json", encode(records))
    print(digest(records))


def stats(rows):
    need(rows and len({r["seed"] for r in rows}) == len(rows), "empty or duplicate observations")
    result = {"n": len(rows), "complete": sum(r["value"] is not None for r in rows)}
    for k in ("lower", "upper"):
        result[k] = str(sum(Fraction(r[k]) for r in rows) / len(rows))
    result["parts"] = {
        k: {"yes": v[True], "no": v[False], "unknown": v[None]}
        for k in rows[0]["parts"]
        for v in [Counter(r["parts"][k] for r in rows)]
    }
    return result


def summarize(day, rows):
    need([(r["label"], r["seed"]) for r in rows] == plan.design(day), "missing, duplicate or reordered case")
    for r in rows:
        expected = adjudicator.verdict(day, r["parts"], r["proof"])
        need(r == dict(day=day, label=r["label"], seed=r["seed"], **expected), "changed verdict")
    if day in days.DAYS:
        need(len({r["proof"]["roster"] for r in rows}) == 1, "initial party not held constant")
    summary = {}
    for label in plan.conditions(day):
        group = [r for r in rows if r["label"] == label]
        n = plan.SIZES[day]
        summary[label] = dict(**stats(group), batches=[stats(group[:n]), stats(group[n:])])
    return {
        "plan": manifest(day),
        "count": len(rows),
        "observations": digest(rows),
        "groups": summary,
        "scope": "fixed native encounters only",
        "rankEligible": False,
    }


def execute(day, work, workers):
    work = Path(work).resolve()
    need(not work.exists() and not work.is_relative_to(ROOT), "use a new directory outside the project")
    work.mkdir(parents=True)
    design = manifest(day)
    write(work / "plan.json", encode(design))
    builder = {
        "1E": mountain_return_edition,
        "3A": steading_guide_edition,
        **{k: r[0] for k, r in days.DAYS.items()},
    }[day]
    folder = builder.build(work)
    verify_bundle(folder, design["edition"])
    jobs = []
    while batch(day, len(jobs)):
        number = str(len(jobs))
        jobs.append(
            Job(
                number,
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "strength.adventure.mission_replay",
                    "--day",
                    day,
                    "--work",
                    str(work),
                    "--batch",
                    number,
                ],
                cwd=ROOT,
                env={"UV_THREADPOOL_SIZE": "1"},
                timeout=920,
            )
        )
    records = []
    for job, res in zip(jobs, run_jobs(jobs, workers=workers), strict=True):
        need(
            job.key == res.key
            and not (res.exitcode != 0 or res.error or res.timed_out or res.stdout_truncated),
            (job.key, res.error, res.stderr.decode(errors="replace")[-600:]),
        )
        rows = json.loads((work / (res.key + ".json")).read_bytes())
        need(digest(rows) == res.stdout.decode().strip(), "changed batch proof")
        records.extend(rows)
    verify_bundle(folder, design["edition"])
    report = summarize(day, records)
    need(
        report["plan"] == design and (work / "plan.json").read_bytes() == encode(design),
        "changed mission programs",
    )
    write(work / "verdicts.jsonl", b"".join(encode(r) + b"\n" for r in records))
    write(work / "report.json", encode(report) + b"\n")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--day", choices=tuple(plan.SIZES), required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = p.parse_args()
    if args.batch is not None:
        run_batch(args.day, args.work.resolve(), args.batch)
    else:
        print(json.dumps(execute(args.day, args.work, args.workers), ensure_ascii=False))


if __name__ == "__main__":
    main()
