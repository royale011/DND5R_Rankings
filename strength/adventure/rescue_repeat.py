"""Fixed fresh encounters, target assignment after a casualty and an enemy reaction control."""

import argparse
from itertools import product
from pathlib import Path

from . import rescue_recall as prior
from . import rescue_trials as trial
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest

PANELS = (("first", 88310001), ("second", 91043001))
SIZE = 64
CONDITIONS = {
    "guard": ("regular", "once", "immediate", "later"),
    "reserve": ("regular", "once", "immediate", "later"),
    "peril": ("regular", "later", "single", "double", "divine", "declined"),
}


def inputs(scene):
    used = (
        {q["seed"] for q in trial.runner.inputs()}
        | {q["seed"] for q in trial.schedule("guard")}
        | {q["seed"] for q in trial.build.earlier.crown.inputs()}
    )
    for block, first in PANELS:
        for n in range(SIZE):
            seed = first + n
            require(seed not in used, "reused starting position")
            used.add(seed)
            for mode, control, option in product(
                trial.build.grid.MODES, (False, True), CONDITIONS[scene]
            ):
                role = {
                    "single": "wish",
                    "double": "combined",
                    "divine": "intervention",
                    "declined": "wish",
                }.get(option, "none")
                action = option if role == "none" else "later"
                req = trial.instructions(
                    "sentence" if scene == "peril" else "guard", action
                )
                req.update(
                    recovery=role,
                    acceptReturn=option != "declined",
                    conserve=scene == "reserve",
                )
                yield {
                    "day": "4A",
                    "mode": mode,
                    "seed": seed,
                    "control": control,
                    "block": block,
                    "style": "regular",
                    "opening": "mass",
                    "plan": "care",
                    "arm": "separate",
                    "version": "both",
                    "scene": scene,
                    "policy": option,
                    "option": "restore",
                    "request": req,
                }


def build(root):
    paths = {}
    for key, base in prior.build(root).items():
        files = trial.build.earlier.native.files(base)
        prior.install(
            files,
            "adventure/icecrown_npcs.mjs",
            [
                (
                    "const pc=members.has(id);let q=null;",
                    """if(f2.arrangement.options.conserve&&id===L[1]&&L.includes(owner)){
        log('reaction-held',{id,caster,feet:space.distance(id,caster)});continue;
      }
      const pc=members.has(id);let q=null;""",
                )
            ],
        )
        paths[key] = trial.build.earlier.native.seal(base.parent, files)
    return paths


def scripts():
    bodies = prior.scripts()
    key = "aftermath_crown_probe.mjs"
    tag = b"'approach-body',"
    require(bodies[key].count(tag) == 1, "changed events")
    bodies[key] = bodies[key].replace(tag, tag + b"'reaction-held','Disrupt Life',")
    return bodies


def label(scene):
    return {
        "scene": scene,
        "rankEligible": False,
        "panels": PANELS,
        "size": SIZE,
        "inputs": digest(list(inputs(scene))),
        "prints": prior.source(),
        "rules": trial.build.sources(),
        "scripts": {n: sha(v) for n, v in scripts().items()},
        "drivers": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "rescue_repeat.py",
                "rescue_recall.py",
                "rescue_life.mjs",
                "rescue_edition.py",
                "rescue_trials.py",
                *trial.build.SCRIPTS,
            )
        },
    }


def run(root, scene, workers):
    trial.runner.execute(
        root,
        workers,
        "4A",
        label(scene),
        scripts(),
        build,
        lambda: inputs(scene),
        trial.address,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("scene", choices=CONDITIONS)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.folder.resolve(), a.scene, a.workers)
