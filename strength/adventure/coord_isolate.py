"""Separate a first-round Counterspell from what is done with a successful reply."""

import argparse
from pathlib import Path

from . import coord_trials as scenario
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = scenario.LAB
CONDITIONS = (("counter", "quiet"), ("hold", "share"), ("hold", "quiet"))


def observer():
    files = scenario.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "const recipients=done&&answer",
                "const recipients=done&&q.share==='quiet'?['cleric']:done&&answer",
            )
        ],
    )
    return files


def held(parent):
    files = LAB.base.files(parent)
    # The observer passes up all opportunities during the first cycle,
    # independently of the name, target or result of any spell.
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                'const choice=decide("guard",notice);',
                'const choice=round===0?"keep":decide("guard",notice);',
            )
        ],
    )
    return LAB.base.seal(parent.parent, files)


def requests(order, response, share):
    return [
        dict(q, openingResponse=response, share=share)
        for q in scenario.query("Cleric", order, "signal", "51b", 64)
    ]


def run(root, out, workers):
    require(
        not root.resolve().is_relative_to(ROOT)
        and not out.exists()
        and not out.is_relative_to(ROOT),
        "new external folder",
    )
    import json

    registry = json.loads((root / "design.json").read_bytes())
    parent = root / "bases/workshop_exit" / registry["actors"]["Cleric"]
    verify_bundle(parent, parent.name)
    out.mkdir()
    caller = LAB.base.seal(out, observer()) / "driver.mjs"
    actors = {"counter": parent, "hold": held(parent)}
    records = []
    for order in scenario.RINGS:
        for response, share in CONDITIONS:
            rows = scenario.replay(
                caller, actors[response], requests(order, response, share), workers
            )
            name = f"{order}-{response}-{share}"
            write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
            records.append([name, digest(rows)])
            print(name, len(rows), flush=True)
    write(
        out / "complete.json",
        encode(
            {
                "caller": caller.parent.name,
                "actors": {k: v.name for k, v in actors.items()},
                "records": records,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers)
