"""Does delaying still help when the rogue naturally precedes room 13?"""

import argparse
from pathlib import Path

from . import signs_study as study
from . import signs_trials as source
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

ARMS = ("hunch", "gesture", "wait", "two")
ORDER = ("rogue", "wizard", "Trobriand", "ordinary-shell", "cleric", "warlock")


def driver(wait):
    files = study.observer(wait)
    install(
        files,
        "driver.mjs",
        [
            (
                "    items: [],",
                "    initiative:" + encode(ORDER).decode() + ",items: [],",
            ),
            ("['vessel-test','studied'", "['initiative-dice','vessel-test','studied'"),
        ],
    )
    return files


def run(root, workers, pilot=False):
    require(
        not root.exists() and not root.is_relative_to(ROOT),
        "new external folder required",
    )
    originals, _ = source.setup(root)
    entries = [
        source.LAB.base.seal(root, driver(wait)) / "driver.mjs"
        for wait in (False, True)
    ]
    labels = []
    for who, base in originals.items():
        parent = study.scene.assemble(
            study.scene.shield.version(base, "hit"), "guard", "column"
        )
        rows = source.queries("fresh", who)
        if pilot:
            rows = rows[:4]
        for plan in ARMS:
            actor = study.bind(parent, plan)
            entry = entries[plan in ("wait", "two")]
            actual = source.LAB.stone_days.jobs(
                [*source.LAB.stone_days.NODE, str(entry), str(actor)], rows, workers, 2
            )
            verify_bundle(actor, actor.name)
            require([r["q"] for r in actual] == rows, "missing initiative control")
            labels.append([who, plan, actor.name, digest(actual)])
            print(who, plan, len(rows), flush=True)
            write(
                root / (who + "-" + plan + ".jsonl"),
                source.LAB.stone_days.lines(actual),
            )
    write(
        root / "manifest.json",
        encode(
            {
                "pilot": pilot,
                "rankEligible": False,
                "drivers": [e.parent.name for e in entries],
                "batches": labels,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.pilot)
