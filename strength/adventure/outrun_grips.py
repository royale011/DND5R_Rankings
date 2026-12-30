"""Paired conditional continuations only. Retain the original open end in the parent."""

import sys
from pathlib import Path

from . import outrun_contact as local
from . import outrun_gate as gate
from . import reacquire_batch as past
from . import reacquire_native as native
from . import reacquire_replay as sim
from . import reacquire_report as source
from . import reacquire_sight as sight
from .captive_report import data
from .chain_catalog import require
from .validation import digest

ARMS = ("follow", "aid")


def groups():
    cards = past.old.party()
    ledger = {
        (
            int(e["seed"]),
            int(e["repeat"]),
            e["mode"],
            e["plan"],
            e["arm"],
            e["policy"],
        ): e["trace"]
        for e in data(source.PUBLIC / "episodes.csv.gz")
        if e["policy"] in ARMS
    }
    for key, k, x, base in past.starts(cards):
        seed, n, mode, song = key
        alt = mode == "alternating"
        for label in ARMS:
            rule = sight.RULES[label]
            r = sim.chase(seed, n, alt, song, x, cards["Ranger"], rule)
            require(ledger.pop((*key, k, label)) == digest(r), "wrong grip")
            if not local.due(r):
                continue
            for arm, choice in local.CASES.items():
                c = local.clock(key, x, r, choice, policy=rule)
                qs = {name: gate.bind(x, r, c, alt, q) for name, q in base.items()}
                yield key, k, label, arm, x, base, r, c, qs
    require(not ledger, "unmatched records")


CODES = {
    "grasp": "635d6ced1a0b11f11ca7bf0d8572a627bf39511c7a6b3fbbfa34f0e8c24586b2",
    "none": "62d597ccb47183a99eaf420e07a70ae4faca49fe5e7094dbd32e16b4cbb07140",
}


def driver(plan):
    code = native.driver(plan == "grasp")
    # Earlier checks have already been bound to the pre-contact state.
    # Keep both physical item transfers and the full duty/resource log.
    require(code.count("night:r.night,transitions,route,") == 1, "missing receipts")
    return code.replace(
        "night:r.night,transitions,route,",
        "night:r.night,transitions:transitions.filter(row=>['recover-egg','receipt'].includes(row[2])),route,",
    )


def run(root, workers):
    past.old.prepare(root, workers)
    jobs = {"grasp": {}, "none": {}}
    for key, _, _, _, _, _, _, _, qs in groups():
        for q in qs.values():
            jobs[key[-1]][digest(q)] = q
    for label, packets in jobs.items():
        music = label == "grasp"
        edition = gate.build(root, music)
        require(edition.name == CODES[label], "wrong duty edition")
        past.old.gate.receipt.execute(
            root,
            workers,
            edition,
            "grip-" + label,
            driver(label),
            list(packets.values()),
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
