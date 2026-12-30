"""Bring the original PCs and receipt back to each measured edge, without touching the archive."""

import sys
from pathlib import Path

from . import outrun_stride as stride
from . import reacquire_batch as earlier
from . import reacquire_native as native
from . import reacquire_replay as replay
from . import reacquire_report as source
from . import reacquire_sight as sight
from .captive_report import data
from .chain_catalog import require
from .validation import digest


def frames():
    keys = {
        (
            int(r["seed"]),
            int(r["repeat"]),
            r["mode"],
            r["plan"],
            r["arm"],
            r["policy"],
        ): (r["trace"], r["paired"])
        for r in data(source.PUBLIC / "episodes.csv.gz")
        if r["paired"]
    }
    cards = earlier.old.party()
    for key, base, x, seats in earlier.starts(cards):
        seed, n, mode, song = key
        for label in earlier.CONFIRMED if base == "relief" else earlier.CARE:
            rule = sight.RULES[label]
            r = replay.chase(
                seed, n, mode == "alternating", song, x, cards["Ranger"], rule
            )
            old, witness = keys.pop((*key, base, label))
            require(old == digest(r), "changed chase")
            if stride.boundary(r) is None:
                continue
            for arm in stride.ENDS:
                branch = stride.project(key, x, r, rule, arm)
                packets = {k: native.bind(q, x, branch) for k, q in seats.items()}
                if arm == "line":
                    require(
                        witness == digest([digest(q) for q in packets.values()]),
                        "wrong pair",
                    )
                yield key, base, label, arm, x, r, branch, packets
    require(not keys, "lost parent arm")


def run(root, workers):
    earlier.old.prepare(root, workers)
    queues = {"grasp": {}, "none": {}}
    for key, _, _, _, _, _, _, req in frames():
        for q in req.values():
            queues[key[-1]][digest(q)] = q
    for plan, options in queues.items():
        version = native.build(root, plan == "grasp")
        require(version.name == earlier.CODE[plan], "edition changed")
        earlier.old.gate.receipt.execute(
            root,
            workers,
            version,
            "edge-" + plan,
            native.driver(plan == "grasp"),
            list(options.values()),
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
