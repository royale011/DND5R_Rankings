"""Run every actual first withdrawal in all five worlds, with identical prefix proof."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import perch_ledger as old
from . import perch_trials as parent
from . import vigil_edition as edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ARMS = ("secure", "watch", "stay", "suspect", "oracle")
ORIGIN = old.PUBLIC


def groups():
    previous = json.loads((ORIGIN / "inputs.json").read_bytes())["index"]["headers"][
        "base"
    ]
    series = iter(map(json.loads, (ORIGIN / "base.jsonl").read_bytes().splitlines()))
    for (m, key, jobs), (ruler, source, uid, _) in zip(
        parent.schedules(), previous, strict=True
    ):
        require((ruler, source) == (m, key), "wrong party")
        ready = []
        for entry in jobs:
            arm, tactic, q, previous = entry
            prior = old.restore(entry, m, next(series))
            if tactic == "recover" and prior["after"]["stage"] == "withdrawn":
                require(
                    all(
                        u[1] == "cove" and u[2] for u in prior["after"]["end"]["people"]
                    )
                    and prior["after"]["end"]["gems"][1][2] is None,
                    "unsupported state",
                )
                ready.append((arm, q, prior))
        yield m, uid, ready
    require(next(series, None) is None, "unlinked case")


def batch(cases):
    for k, q, r in cases:
        for mode in ARMS:
            j = deepcopy(q)
            j["world"]["situation"]["vigil"] = mode
            yield k, mode, j, r


def protocol(groups):
    return {
        "rankEligible": False,
        "scope": "one-reentry",
        "parent": sha((ORIGIN / "summary.json").read_bytes()),
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                *edition.EXTRA,
                "vigil_edition.py",
                "vigil_trials.py",
                "treasury_transport.py",
            )
        },
        "jobs": [
            [m, u, digest([[k, t, q] for k, t, q, _ in batch(rows)])]
            for m, u, rows in groups
        ],
    }


def execute(source, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "new external output",
    )
    out.mkdir(parents=True, exist_ok=True)
    schedule = list(groups())
    spec = protocol(schedule)
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "changed job")
    native = next(parent.edge.study.run.parent.batches(False))[3]
    heads = []
    for m, uid, cases in schedule:
        engine = edition.build(source, out, uid, native)
        jobs = list(batch(cases))
        pins = []
        for i in range(0, len(jobs), 60):
            part = jobs[i : i + 60]
            requests = [q for _, _, q, _ in part]
            file = out / f"{engine.name}-{i}.json"
            if not file.exists():
                rows = parent.transport.jobs(engine, requests, workers)
                write(file, encode([digest(requests), digest(rows), rows]))
            x, y, rows = json.loads(file.read_bytes())
            require(
                len(part) == len(rows) and x == digest(requests) and y == digest(rows),
                "different record",
            )
            for (k, t, q, prior), r in zip(part, rows, strict=True):
                first = r["first"]
                require(
                    first["prior"]
                    == parent.reproduce(
                        prior["prior"], first["prior"]["initial"]["prior"]
                    )
                    and first["after"]["initial"] == prior["after"]["initial"]
                    and r["after"]["aid"] == prior["after"]["aid"]
                    and r["after"]["shore"]["people"]
                    == prior["after"]["end"]["people"],
                    f"not the same withdrawal {k} {t} {q['world']['seed']}",
                )
            pins.append([x, y])
            print(m, i + len(part), len(jobs), flush=True)
        heads.append([m, uid, engine.name, pins])
        verify_bundle(engine, engine.name)
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.out.resolve(), a.workers)
