"""Reproduce open 1E endpoints. Do not treat withdrawal as a new commitment to enter."""

import argparse
import json
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path
from . import return_bounds as bounds
from .field_profiles import _pin, physical_set, require
from .live_pilot import sha, write
from .validation import digest, encode, verify_bundle

risk = bounds.risk


def inspect(script, folder, record):
    mode = record["choice"]
    world = dict(risk.days.experiments("1E")["entry"][mode], seed=record["seed"])
    (row,) = risk.days.execute([script, folder], [world])
    require(
        row["world"] == world and digest(row) == record["witness"], "different endpoint"
    )
    actors = row["end"]["actors"]
    checked = risk.mission_outcomes.mountain(row)
    require(
        checked["parts"] == record["parts"]
        and [x["id"] for x in actors if x["dead"]] == record["dead"],
        "changed death or withdrawal fact",
    )
    return dict(
        seed=world["seed"],
        choice=mode,
        prior=record["witness"],
        end=row["end"]["at"],
        stop=row["end"]["stop"],
        entrants=risk.mountain_entry.front(row)["events"],
        positions={
            a["id"]: [a["at"], a["point"], a["hp"], a["dead"], a["stable"]]
            for a in actors
        },
        allOutside=all(
            a["at"] == "outside" and a["hp"] > 0 and not a["dead"] for a in actors
        ),
        gaps=row["end"]["gaps"],
        attempts=len(row["force"]),
        adapted=len(row["adapted"]),
    )


def pending(rows, judged):
    witnesses = {(r["choice"], r["seed"]): r["entered"] for r in judged["observations"]}

    def unresolved(r):
        entered = (
            bounds.MEMBERS
            if r["parts"]["entrance"]
            else witnesses.get((r["choice"], r["seed"]), {})
        )
        return F(r["lower"]) < bounds.cap(r, entered)

    return [r for r in rows if unresolved(r)]


def run(work, script, workers):
    meta, rows = bounds.read_inputs(work)
    judged = json.loads((work / "bounded.json").read_bytes())
    require(
        sha(script.read_bytes())
        == json.loads((risk.REFERENCE / "feedback.json").read_bytes())["referee"],
        "unreviewed referee",
    )
    sample = pending(rows, judged)
    folders = {c: work / k for c, k in meta["plan"]["editions"].items()}
    for p in folders.values():
        verify_bundle(p, p.name)
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(inspect, script, folders[r["choice"]], r) for r in sample]
        out = [j.result() for j in jobs]
    write(
        work / "open.json",
        encode(
            dict(
                rankEligible=False,
                observations=out,
                prior=digest(judged),
                program=sha(Path(__file__).read_bytes()),
            )
        ),
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("work", type=Path)
    a.add_argument("script", type=Path)
    a.add_argument("--workers", type=int, default=1)
    args = a.parse_args()
    run(args.work, args.script, args.workers)
