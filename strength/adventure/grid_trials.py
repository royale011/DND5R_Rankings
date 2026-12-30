"""Re-run the same declaring actors through each entire day, in isolated processes."""

import argparse
import json
from pathlib import Path

from . import grid_edition as edition
from . import harbor_matching as matching
from . import harbor_pairs as pairs
from . import harbor_trials as prior
from . import stone_days as driver
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle


def tasks(spec, place):
    # Same first successful Guide scores in each layout. Do not sample a
    # different ally when changing the terrain or the amount of protection.
    cases = matching.schedule(spec["subjects"], place)
    out = []
    for q in cases:
        if q["label"] == "position":
            out.append(q)
            out.append(
                dict(q, label="protected", world=dict(q["world"], b13Cover="total"))
            )
        elif q["world"]["subject"] in pairs.PROBES and (
            q["label"] == "regular" or q["world"]["seed"] == pairs.BATCHES[0]
        ):
            out.append(q)
    return out


def plans():
    base, aligned = edition.parents()
    for parent in aligned["groups"]:
        (spec,) = [p for p in base["groups"] if p["edition"] == parent["parent"]]
        plan = tasks(spec, parent["placement"])
        if plan:
            for mode in edition.MODES:
                yield parent["edition"], spec["native"], parent["placement"], mode, plan


def simulate(work, source, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "grid.json").exists(),
        "external work directory required",
    )
    work.mkdir(parents=True, exist_ok=True)
    result = []
    sources = edition.sources()
    for stamp, native, place, mode, plan in plans():
        prior.clone(source, work, native)
        child = edition.build(work, source, stamp, mode)
        print(len(result) + 1, len(plan), place, mode, child.name, flush=True)
        target = work / (child.name + ".jsonl")
        seal = work / (child.name + ".receipts.json")
        if target.exists():
            require(seal.is_file(), "incomplete trial, rerun into a fresh directory")
            rows = list(map(json.loads, target.read_bytes().splitlines()))
            require(
                json.loads(seal.read_bytes())
                == [child.name, digest(plan), digest(rows)],
                "stale trial",
            )
        else:
            rows = driver.jobs(
                [*driver.NODE, str(child / "verify.mjs"), str(child)], plan, workers, 2
            )
        verify_bundle(child, child.name)
        require(
            len(rows) == len(plan)
            and all(
                (
                    r["label"],
                    r["seed"],
                    r["team"]["subject"],
                    r["team"]["partner"],
                    r["grid"]["mode"],
                    r["rankEligible"],
                )
                == (
                    q["label"],
                    q["world"]["seed"],
                    q["world"]["subject"],
                    q["world"]["partner"],
                    mode,
                    False,
                )
                for r, q in zip(rows, plan, strict=True)
            ),
            "unpaired play",
        )
        if not target.exists():
            write(target, driver.lines(rows))
            write(seal, encode([child.name, digest(plan), digest(rows)]))
        result.append(
            {
                "parent": stamp,
                "manifest": json.loads((child / "manifest.json").read_bytes()),
                "edition": child.name,
                "native": native,
                "placement": place,
                "mode": mode,
                "plan": digest(plan),
                "records": digest(rows),
            }
        )
    write(
        work / "grid.json",
        encode({"groups": result, "sources": sources, "rankEligible": False}),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("parents", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    simulate(args.work.resolve(), args.parents.resolve(), args.workers)
