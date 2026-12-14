"""Whole-party corridor replays from sealed expedition actors, never from an inferred save."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import aftermath_evidence as old
from . import aftermath_trials as previous
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NAMES = ("early", "base", "conserve", "advance", "hold", "insist", "signal", "joint")
PLANS = ("mass", "care")
LAYOUTS = ("near", "apart")
STARTS = {
    "original": (22146101, 22679201),
    "fresh": (24430111, 24932411),
    "validation": (25864101, 25977201),
    "blocked": (25298101,),
}
SCRIPT = HERE / "exit_replay.mjs"


def requests():
    for cohort, starts in STARTS.items():
        for start in starts:
            for n, plan, layout, control in product(
                range(4 if cohort == "blocked" else 32), PLANS, LAYOUTS, (False, True)
            ):
                yield {
                    "day": "4D",
                    "mode": "straight",
                    "seed": start + n,
                    "plan": plan,
                    "layout": layout,
                    "control": control,
                    "blocked": cohort == "blocked",
                    "cohort": cohort,
                }


def address(q):
    return q["plan"], q["control"]


def programs():
    label, _ = json.loads((old.PUBLIC / "4D-input.json").read_bytes())
    pool = {
        (k, c): n
        for (mode, k, c), n in label["programs"]
        if k in PLANS and mode == "straight"
    }
    require(set(pool) == set(product(PLANS, (False, True))), "wrong roster")
    return pool


def contract():
    batch = list(requests())
    require(
        len({digest(q) for q in batch}) == len(batch) == 1568,
        "incomplete or repeated request",
    )
    return {
        "rankEligible": False,
        "requests": digest(batch),
        "orders": list(NAMES),
        "programs": [[p, c, n] for (p, c), n in sorted(programs().items())],
        "scripts": {
            k: sha((HERE / k).read_bytes())
            for k in ("exit_replay.mjs", "exit_orders.mjs", "exit_trials.py")
        },
        "prior": sha((old.PUBLIC / "4D-input.json").read_bytes()),
    }


def materialize(work):
    branches = {}
    for (plan, control), expected in programs().items():
        path = edition.build(work / "bases", "4D", "straight", plan, control)
        require(path.name == expected, "different workshop or character material")
        branches[plan, control] = path
    return branches


def validate_job(q, result, program):
    require(
        result["rankEligible"] is False
        and result["input"] == q
        and result["edition"] == program
        and tuple(result["result"]) == NAMES,
        "replaced cohort or missing team",
    )
    return digest(result)


def run(work, workers):
    require(
        not work.is_relative_to(ROOT), "use an isolated directory outside the project"
    )
    work.mkdir(parents=True, exist_ok=True)
    label = contract()
    plan = work / "index.json"
    if not plan.exists():
        write(plan, encode(label))
    require(plan.read_bytes() == encode(label), "incompatible run")
    branches = materialize(work)
    rows = work / "episodes"
    rows.mkdir(exist_ok=True)
    jobs = list(requests())
    receipts = []
    print("opening", len(jobs), digest(label), flush=True)
    for i in range(0, len(jobs), 48):
        todo = []
        parts = []
        for q in jobs[i : i + 48]:
            k = digest(q)
            bundle = branches[address(q)]
            path = rows / (k + ".json.gz")
            tmp = rows / (k + ".part")
            parts.append((q, bundle, path, tmp))
            if path.exists():
                continue
            if tmp.exists():
                validate_job(q, previous.load(tmp), bundle.name)
                continue
            args = [{**q, "where": str(tmp)}]
            todo.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(SCRIPT),
                        str(bundle),
                        json.dumps(args),
                    ],
                    timeout=120,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        if todo:
            for r in run_jobs(todo, workers):
                require(
                    r.exitcode == 0
                    and not r.error
                    and not r.timed_out
                    and not r.stdout_truncated,
                    "exit session "
                    + r.key
                    + ":"
                    + r.stderr.decode(errors="replace")[-2200:],
                )
        for q, bundle, path, tmp in parts:
            data = previous.load(path if path.exists() else tmp)
            receipts.append(validate_job(q, data, bundle.name))
            if not path.exists():
                tmp.replace(path)
        print("matched", len(receipts), flush=True)
    for folder in branches.values():
        verify_bundle(folder, folder.name)
    result = encode({"index": digest(label), "runs": receipts})
    complete = work / "complete.json"
    if not complete.exists():
        write(complete, result)
    require(complete.read_bytes() == result, "changed receipt list")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.work.resolve(), args.workers)
