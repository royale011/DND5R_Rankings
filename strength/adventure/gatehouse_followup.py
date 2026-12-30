"""Separate the extra space at the turn from changing actions after getting stuck."""

import argparse
import json
from pathlib import Path

from . import expedition_run as run
from . import gatehouse_adapt as adapt
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

# Two previously unused blocks, fixed before inspecting their outcomes.
FRESH = (3621149, 3937403)
BLOCK = 64
SCRIPT = adapt.batch.SCRIPT


def compare(work, workers):
    require(not work.is_relative_to(ROOT), "external output required")
    orig, _ = run.eligible()
    src = work / "controls"
    prev = json.loads((src / "gate.json").read_bytes())["editions"]
    other = work / "adaptive"
    alt = json.loads((other / "adaptive.json").read_bytes())["editions"]
    dest = work / "additional"
    dest.mkdir()
    extra = [n + i for n in FRESH for i in range(BLOCK)]
    require(not set(extra) & {r["seed"] for r in orig}, "overlap")
    cases = []
    hashes = {}
    for mode in run.MODES:
        h = prev["signal/" + mode]
        base = src / h
        queue = adapt.build(dest, base, h, queue_only=True)
        hashes[mode] = queue.name
        pages = {"queue": queue, "signal": base, "adaptive": other / alt[mode]}
        for kind, folder in pages.items():
            verify_bundle(folder, folder.name)
            tests = (
                [p["seed"] for p in orig if p["choice"] == mode]
                if kind == "queue"
                else []
            )
            if mode != "ordinary":
                tests += extra
            if not tests:
                continue
            req = [{"choice": mode, "stage": kind, "seed": n} for n in tests]
            rows = run.old.jobs(
                [*run.old.NODE, str(SCRIPT), str(folder)], req, workers, 6
            )
            require(
                all(
                    all(r[k] == q[k] for k in q) for r, q in zip(rows, req, strict=True)
                ),
                "wrong intervention order",
            )
            cases.extend(rows)
            write(dest / (mode + "-" + kind + ".jsonl"), run.old.lines(rows))
            print(kind, mode, len(rows), flush=True)
    write(dest / "paired.jsonl", run.old.lines(cases))
    write(
        dest / "paired.json",
        encode(
            {
                "editions": hashes,
                "extra": extra,
                "rankEligible": False,
                "checksum": digest(cases),
            }
        ),
    )


def confirm(work, workers):
    require(not work.is_relative_to(ROOT), "external output required")
    initial, _ = run.eligible()
    source = work / "controls"
    sig = json.loads((source / "gate.json").read_bytes())["editions"]
    extra = [n + i for n in FRESH for i in range(BLOCK)]
    out = work / "visible"
    out.mkdir()
    choices = []
    versions = {}
    traces = []
    for mode in run.MODES:
        addr = sig["signal/" + mode]
        folder = adapt.build(out, source / addr, addr, selective=True)
        versions[mode] = folder.name
        tests = [p["seed"] for p in initial if p["choice"] == mode]
        more = extra if mode != "ordinary" else []
        request = [
            {"choice": mode, "stage": "selective", "seed": n} for n in tests + more
        ]
        current = run.old.jobs(
            [*run.old.NODE, str(SCRIPT), str(folder)], request, workers, 6
        )
        require(
            all(
                all(r[k] == q[k] for k in q)
                for r, q in zip(current, request, strict=True)
            ),
            "invalid test order",
        )
        write(out / (mode + ".jsonl"), run.old.lines(current))
        choices.extend(current)
        group = [
            {"choice": mode, "seed": x["seed"], "plan": label}
            for x in current
            if x["seed"] in tests and x["stopped"] == "regroup-at-outer-edge"
            for label in adapt.OPTIONS
        ]
        nxt = run.old.jobs(
            [*run.old.NODE, str(run.SCRIPT), str(folder), "journey"], group, workers, 2
        )
        traces.extend(nxt)
        print("selective", mode, len(current), len(nxt), flush=True)
    write(out / "policy.jsonl", run.old.lines(choices))
    write(out / "trials.jsonl", run.old.lines(traces))
    write(
        out / "policy.json",
        encode(
            {
                "editions": versions,
                "extra": extra,
                "rankEligible": False,
                "checksum": digest(choices),
                "followup": digest(traces),
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    (confirm if args.confirm else compare)(args.work.resolve(), args.workers)
