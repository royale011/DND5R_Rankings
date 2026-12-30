"""Two-room pressure when the rogue has seen a named depiction or knows only the name."""

import argparse
from pathlib import Path

from . import inscription
from . import signs_study as study
from . import signs_trials as source
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

PLANS = ("hunch", "wait")
MEMORY = ("51b", "name")


def driver(plan, memory):
    require(plan in PLANS and memory in MEMORY, "unknown joint instruction")
    files = study.observer(plan == "wait")
    files["inscription.mjs"] = (inscription.HERE / "inscription.mjs").read_bytes()
    files["driver.mjs"] = (
        b"import {likeness} from './inscription.mjs';\n" + files["driver.mjs"]
    )
    install(
        files,
        "driver.mjs",
        [
            ("let probed=null;", "let probed=null;const sightings=[];"),
            (
                "        spend(find('dagger-body'));",
                """        // This particular mandate demands confirmation of identity.
        // A name, a motionless stranger or a later awakening alone does
        // not identify the person. Do not send a fact to the other room.
        assert.ok(id==='rogue'&&here.room==='11c');
        const identification=likeness({rogue:'MEMORY'},id,here);
        sightings.push([t.round,id,here.room,here.body,identification]);
        if(identification)spend(find('dagger-body'));
        else if(here.body!=='destroyed')spend(find('life-dodge'));""".replace(
                    "MEMORY", memory
                ),
            ),
            ("const observation = {probed,", "const observation = {probed,sightings,"),
            ("{q,probed:b.probed,", "{q,sightings:b.sightings,probed:b.probed,"),
        ],
    )
    return files


def run(root, workers):
    require(
        not root.exists() and not root.is_relative_to(ROOT),
        "new external folder required",
    )
    originals, _ = source.setup(root)
    labels = []
    pins = inscription.source()
    for who, parent in originals.items():
        folder = study.scene.assemble(
            study.scene.shield.version(parent, "hit"), "guard", "column"
        )
        rows = source.queries("fresh", who)
        for plan in PLANS:
            actor = study.bind(folder, plan)
            for mark in MEMORY:
                entry = source.LAB.base.seal(root, driver(plan, mark)) / "driver.mjs"
                result = source.LAB.stone_days.jobs(
                    [*source.LAB.stone_days.NODE, str(entry), str(actor)],
                    rows,
                    workers,
                    2,
                )
                verify_bundle(actor, actor.name)
                require([r["q"] for r in result] == rows, "missing portrait comparison")
                labels.append(
                    [who, plan, mark, actor.name, entry.parent.name, digest(result)]
                )
                write(
                    root / (f"{who}-{plan}-{mark}" + ".jsonl"),
                    source.LAB.stone_days.lines(result),
                )
                print(who, plan, mark, len(result), flush=True)
    write(
        root / "manifest.json",
        encode({"rankEligible": False, "sources": pins, "batches": labels}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.out.resolve(), args.workers)
