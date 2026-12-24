"""Only load real corridor deliveries. The old result is a checksum, not a decision input."""

import sys
from pathlib import Path

from . import reacquire_native as live
from . import reacquire_replay as run
from . import reacquire_sight as rules
from . import watchhouse_batch as old
from . import watchhouse_report as archive
from .captive_report import data
from .chain_catalog import require
from .validation import digest

CODE = {
    "grasp": "e7682f7bcec8d51426c7b487dd9553f4db4126d8c95ad32eccf89b393c4b445a",
    "none": "ac1a3d25370cf606fc9872c7796a4c206355b436d7487c03c89f4272c1c69e61",
}
DRIVER = {p: digest(live.driver(p == "grasp")) for p in CODE}
CONFIRMED = (
    "follow",
    "no-lead",
    "early",
    "aid",
    "foot",
    "rescue",
    "divert",
    "scan",
    "guard",
    "guard-aid",
    "last",
    "two",
    "two-aid",
)
CARE = ("follow", "aid")


def starts(cards):
    paid = {
        (int(r["seed"]), int(r["repeat"]), r["mode"], r["plan"], r["policy"]): r[
            "paired"
        ]
        for r in data(archive.PUBLIC / "holds.csv.gz")
        if r["policy"] in ("relief", "cure") and r["delivery"] == "1"
    }
    for key, arm, _, x, q in old.trials(cards, ("relief", "cure")):
        if x["reached"]:
            require(
                paid.pop((*key, arm))
                == digest([digest(packet) for packet in q.values()]),
                "changed delivery receipt",
            )
            if arm == "relief" or x["heals"]:
                yield key, arm, x, q
    require(not paid, "omitted receipt")


def groups(cards, only=None):
    for key, arm, x, q in starts(cards):
        seed, n, mode, plan = key
        for name in CARE if arm == "cure" else rules.RULES:
            if only and (name not in only or name not in CONFIRMED):
                continue
            r = run.chase(
                seed,
                n,
                mode == "alternating",
                plan,
                x,
                cards["Ranger"],
                rules.RULES[name],
            )
            req = (
                {k: live.bind(base, x, r) for k, base in q.items()}
                if name in CONFIRMED
                else {}
            )
            yield key, arm, x, name, r, req


def execute(root, workers, only=CONFIRMED):
    require(set(only) <= set(CONFIRMED), "only confirmed schedules")
    old.prepare(root, workers)
    queue = {"grasp": {}, "none": {}}
    for key, _, _, _, _, requests in groups(old.party(), only):
        for q in requests.values():
            queue[key[-1]][digest(q)] = q
    for plan, packets in queue.items():
        music = plan == "grasp"
        edition = live.build(root, music)
        require(edition.name == CODE[plan], "unknown ledger")
        old.gate.receipt.execute(
            root,
            workers,
            edition,
            "trail-" + plan,
            live.driver(music),
            list(packets.values()),
        )


if __name__ == "__main__":
    execute(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or CONFIRMED)
