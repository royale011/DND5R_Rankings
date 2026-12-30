"""Treat equal seconds as distinct turns. Register decisions before outcomes."""

import argparse
from itertools import product
from pathlib import Path

from . import frontier_confirm as runner
from . import rescue_edition as build
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest

PANELS = (("first", 76001801), ("second", 78672001))
SIZE = 64
SCENES = ("guard", "sentence", "camp")
DURING = (
    "regular",
    "ordinary",
    "keep",
    "immediate",
    "once",
    "earlier",
    "later",
    "cautious",
    "bold",
    "private",
    "warning",
)
BEFORE = ("rest", "rumour", "refuse", "force", "lightning", "ward", "both")


def arms(scene):
    require(scene in SCENES, "not registered")
    return BEFORE if scene == "camp" else DURING


def instructions(scene, policy):
    require(policy in arms(scene), "unknown commitment")
    preparing = scene == "camp"
    tactic = (
        "regular"
        if preparing or policy in ("cautious", "bold", "warning", "private")
        else policy
    )
    return {
        "rule": tactic,
        "style": policy if policy in ("cautious", "bold") else "regular",
        "execution": scene == "sentence",
        "alarm": policy == "warning",
        "publicOrder": policy != "private",
        "night": preparing,
        "intel": (
            "lightning"
            if policy == "lightning"
            else "force" if preparing and policy not in ("rest", "ward") else "none"
        ),
        "grave": preparing,
        "verified": preparing and policy not in ("rumour", "rest"),
        "accept": policy not in ("refuse", "ward", "rest"),
        "ward": policy in ("ward", "both"),
    }


def schedule(scene, pilot=False):
    used = {q["seed"] for q in runner.inputs()} | {
        q["seed"] for q in build.earlier.crown.inputs()
    }
    for block, start in ([("pilot", 85119001)] if pilot else PANELS):
        for seed in range(start, start + (3 if pilot else SIZE)):
            require(seed not in used, "overlap")
            used.add(seed)
            for mode, control, policy in product(
                build.grid.MODES, (False, True), arms(scene)
            ):
                yield {
                    "day": "4A",
                    "seed": seed,
                    "mode": mode,
                    "control": control,
                    "plan": "care",
                    "opening": "mass",
                    "block": block,
                    "version": "both",
                    "style": "regular",
                    "arm": "separate",
                    "option": "restore",
                    "scene": scene,
                    "policy": policy,
                    "request": instructions(scene, policy),
                }


def scripts():
    files = build.earlier.scripts("4A")
    key = "aftermath_crown_probe.mjs"
    content = files[key].decode()
    for old, new in [
        (
            "openFrostwing({ seed: q.seed,",
            "openFrostwing({ request:q.request,seed: q.seed,",
        ),
        ("h.session.advanceTo(180);", "h.session.advanceTo(h.camp.entry+180);"),
        (
            "'wish-attempt',",
            """'wish-attempt','pledge-seen','ward-spent','rescue-decision','resistance',
        'sentence','dragon-damage','chain','counter','counter-interrupted','main',""",
        ),
        ("    begin,", "    begin,camp:h.camp,"),
    ]:
        require(content.count(old) == 1, "changed observer")
        content = content.replace(old, new)
    files[key] = content.encode()
    return files


def label(scene, pilot):
    return {
        "rankEligible": False,
        "primary": "regular",
        "scene": scene,
        "pilot": pilot,
        "cases": digest(list(schedule(scene, pilot))),
        "pins": build.sources(),
        "observers": {n: sha(b) for n, b in scripts().items()},
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (
                *build.SCRIPTS,
                "rescue_edition.py",
                "rescue_trials.py",
                "frontier_follow.py",
                "frontier_confirm.py",
                "draw_scopes.mjs",
                "frontier_wish.mjs",
            )
        },
    }


def address(q):
    return q["mode"], q["control"]


def play(root, scene, workers, pilot):
    runner.execute(
        root,
        workers,
        "4A",
        label(scene, pilot),
        scripts(),
        build.build,
        lambda: schedule(scene, pilot),
        address,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("scene", choices=SCENES)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    play(a.directory.resolve(), a.scene, a.workers, a.pilot)
