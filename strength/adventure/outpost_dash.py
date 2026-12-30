"""Matched fifth-turn escape from 11c, separated from the chosen history."""

import json

from . import outpost_entry as entry
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = entry.LAB


def actor(root):
    files = LAB.base.files(root)
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "!openMain(id) && disengaged && movement(id)>0",
                "!openMain(id) && (disengaged || left>movement(id)) && movement(id)>0",
            ),
        ],
    )
    return LAB.base.seal(root.parent, files)


def driver():
    files = entry.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "assert.ok(spend(find('withdraw-disengage')));",
                "assert.ok(spend(find(t.round===4?'withdraw-dash':'withdraw-disengage')));",
            )
        ],
    )
    return files


def candidates(records):
    # If the rogue stood up on the last turn, both measurement rules
    # must be replayed, even if the shorter route had enough movement.
    selected = {
        b["q"]["seed"]
        for b in records
        for e in b.get("effects", ())
        if e["type"] == "cunning-dash" and e["round"] == 4 and e["prior"] == 15
    }
    return [b for b in records if b["q"]["seed"] in selected]


def run(root, out, workers):
    require(
        not root.resolve().is_relative_to(ROOT)
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT),
        "outside only",
    )
    out.mkdir()
    proof = json.loads((root / "entry/complete.json").read_bytes())
    caller = LAB.base.seal(out, driver()) / "driver.mjs"
    dest = {}
    results = []
    for label, key in proof["rows"]:
        data = list(
            map(
                json.loads,
                (root / "entry" / (label + ".jsonl")).read_bytes().splitlines(),
            )
        )
        require(digest(data) == key, "different baseline")
        base = candidates(data)
        if not base:
            continue
        who = label.split("-")[0]
        if who not in dest:
            folder = root / "all/bases/workshop_exit" / proof["actors"][who]
            verify_bundle(folder, folder.name)
            dest[who] = actor(folder)
        rows = entry.expedition.execute(
            caller, dest[who], [r["q"] for r in base], workers
        )
        verify_bundle(dest[who], dest[who].name)
        results.append([label, dest[who].name, rows])
        print(label, len(rows), flush=True)
    write(
        out / "runs.json",
        encode(
            {"rankEligible": False, "entry": caller.parent.name, "results": results}
        ),
    )


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers)
