"""The only process doing discovery. Input contains no labels, seeds, rank or outcomes."""

import hashlib
import json
import os
import resource
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from offers import Need, Person, discover

GOAL = ("entryToken", "cargo")
PRIOR = "before contact"


def bindings(transfer):
    # The unused reserve for the item to be picked up is already debited for everyone.
    return (Need("cargo", None, 0, PRIOR), Need("entryToken", transfer, 400, PRIOR))


def parse(row):
    actor, alternate, people = row
    return (
        actor,
        alternate,
        tuple(
            Person(i, tuple(a), tuple(b), s, m, h, t) for i, a, b, s, m, h, t in people
        ),
    )


def seal(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def build(source, output):
    start = perf_counter_ns()
    stats = Counter()
    gen = 0
    with source.open("rb") as stream, output.open("xb") as dest:
        for raw in stream:
            actor, alternate, people = parse(json.loads(raw))
            begin = perf_counter_ns()
            choices, attempts, plans = discover(
                people, bindings(actor), GOAL, PRIOR, 1, alternate
            )
            gen += perf_counter_ns() - begin
            stats.update(
                inputs=1,
                before=attempts,
                kept=len(plans),
                actions=sum(map(len, choices)),
            )
            dest.write(
                json.dumps(
                    [hashlib.sha256(raw).hexdigest(), plans], separators=(",", ":")
                ).encode()
                + b"\n"
            )
        dest.flush()
        os.fsync(dest.fileno())
    print(
        json.dumps(
            dict(
                scope=stats,
                input=seal(source),
                output=seal(output),
                coreNS=gen,
                elapsedNS=perf_counter_ns() - start,
                peakKiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            )
        )
    )


if __name__ == "__main__":
    build(*(Path(x) for x in sys.argv[1:]))
