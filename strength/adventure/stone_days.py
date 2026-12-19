"""Paired continuations of the old 1E ordinary sample. No eligible ranking."""

import argparse
import json
import subprocess
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import regroup_state
from . import return_bounds as bounds
from . import stone_tooth_edition as edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/stone-20261214"
PREFIX = HERE / "stone_prefix.mjs"
PLAY = HERE / "stone_replay.mjs"
NODE = ["node", "--v8-pool-size=1"]


def inputs():
    vol = edition.VOLUME
    prior, rows = bounds.read_inputs(vol)
    require(
        prior["plan"]["editions"]["ordinary"] == edition.FRONT, "old expedition changed"
    )
    judged = json.loads((vol / "bounded.json").read_bytes())
    opened = json.loads((vol / "open.json").read_bytes())
    require(opened["prior"] == digest(judged), "different set of open outcomes")
    all_cases = bounds.risk.cases(bounds.risk.FIRST)
    old = [r for r in rows if r["choice"] == "ordinary"]
    actual = [
        r for r in regroup_state.pending(rows, judged) if r["choice"] == "ordinary"
    ]
    observations = [r for r in opened["observations"] if r["choice"] == "ordinary"]
    require(
        [r["seed"] for r in old] == all_cases
        and len(all_cases) == 512
        and [(r["seed"], r["witness"]) for r in actual]
        == [(r["seed"], r["prior"]) for r in observations]
        and len(actual) == 22
        and all(
            r["allOutside"] and r["attempts"] == 4 and not r["entrants"]
            for r in observations
        ),
        "wrong boundary or seeds",
    )
    return old, {r["seed"]: r for r in observations}


def jobs(cmd, requests, workers, width):
    runs = [
        Job(
            str(i),
            [*cmd, json.dumps(requests[i : i + width])],
            timeout=240,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i in range(0, len(requests), width)
    ]
    results = []
    for r in run_jobs(runs, workers):
        require(
            r.exitcode == 0
            and not r.stdout_truncated
            and not r.timed_out
            and not r.error,
            f"run {r.key}: {r.error} " + r.stderr.decode(errors="replace"),
        )
        results.extend(map(json.loads, r.stdout.splitlines()))
    require(len(results) == len(requests), "incomplete replay")
    return results


def lines(records):
    return b"".join(encode(r) + b"\n" for r in records)


def run(work, workers=1):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "use an external run directory")
    work.mkdir(parents=True, exist_ok=False)
    old, pending = inputs()
    front = edition.cold(work)
    folder = edition.build(work, front)
    print("edition", folder.name, flush=True)
    plans = json.loads(subprocess.check_output([*NODE, PLAY, folder, "[]"]))
    seeds = [row["seed"] for row in old]
    prefix = jobs([*NODE, str(PREFIX), str(folder), str(front)], seeds, workers, 6)
    check_prefix(prefix, old, pending)
    write(work / "prefix.jsonl", lines(prefix))
    print("prefix", len(prefix), flush=True)
    req = [{"seed": n, "plan": p} for p in plans for n in pending]
    runs = jobs([*NODE, str(PLAY), str(folder)], req, workers, 2)
    require(
        [(r["seed"], r["plan"]) for r in runs] == [(r["seed"], r["plan"]) for r in req],
        "wrong plan order",
    )
    write(work / "full.jsonl", lines(runs))
    write(
        work / "execution.json",
        encode(
            {
                "edition": folder.name,
                "plans": plans,
                "prefix": digest(prefix),
                "full": digest(runs),
            }
        ),
    )
    verify_bundle(folder, folder.name)
    verify_bundle(front, edition.FRONT)
    print("continuations", len(runs), flush=True)


def check_prefix(rows, old, pending):
    require(len(rows) == len(old), "missing openings")
    for r, p in zip(rows, old, strict=True):
        require(
            (r["seed"], r["before"], r["hp"], r["dead"])
            == (p["seed"], p["end"], p["hp"], p["dead"])
            and r["rankEligible"] is False,
            "changed entry sample " + str(p["seed"]),
        )
        if r["seed"] in pending:
            require(
                r["regroup"] and r["after"] < r["before"] and r["removed"] > 0,
                "no verified handover",
            )
        else:
            require(
                not r["regroup"]
                and r["before"] == r["after"]
                and r["removed"] == 0
                and r["stopped"] == p["stop"],
                "unrelated stop changed",
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    run(args.work, args.workers)
