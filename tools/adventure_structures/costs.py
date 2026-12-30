"""Independently time the two search loops and compare the complete journals."""

import dataclasses
import json
import sys
from collections import Counter
from pathlib import Path

import flight
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def measure(work, cache):
    original = flight.run_jobs
    counters = {}
    for mode in ("js", "native"):
        out = work / ("kernel-" + mode)
        rows = []

        def observed(jobs, n, rows=rows):
            jobs = [
                dataclasses.replace(job, env={**job.env, "MEASURE_KERNEL": "yes"})
                for job in jobs
            ]
            res = original(jobs, n)
            for r in res:
                found = [
                    json.loads(t[7:])
                    for t in r.stdout.splitlines()
                    if t.startswith(b"kernel ")
                ]
                require(len(found) == 1, "no kernel counter")
                rows.extend(found)
            return res

        flight.run_jobs = observed
        try:
            flight.run(
                cache, work / ("new-" + mode), out, "2A", "standard", "mixed", "fast"
            )
        finally:
            flight.run_jobs = original
        flight.compare(out, work / "profile-2A", "2A", "mixed")
        counters[mode] = dict(sum(map(Counter, rows), Counter()))
    require(
        counters["js"]["roleCalls"] == counters["native"]["nativeCalls"] > 0,
        "unmatched cold plans",
    )
    (work / "kernel.json").write_bytes(encode(counters))
    print(counters)


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:3]))
