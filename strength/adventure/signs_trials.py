"""Full paired starts. Replay decisions before reading their task and survival scores."""

import argparse
from pathlib import Path

from . import signs_edition as scene
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

LAB = scene.kit.room
SEATS = LAB.NAMES
FRESH = (37268001, 37792001)


def schedule(extra=False):
    if extra:
        for style in ("first", "triage"):
            for who in SEATS:
                yield "fresh", style, "announced", who
        return
    # Hold all cells fixed before observing the results. The checks against
    # the earlier 512 starts use the same keys and choices as the prior PR.
    for who in SEATS:
        yield "old", "guard", "hit", who
    for style in ("first", "triage", "name", "target"):
        yield "old", style, "hit", "Cleric"
    for style, info in (
        ("guard", "hit"),
        ("guard", "announced"),
        ("first", "hit"),
        ("triage", "hit"),
    ):
        for who in SEATS:
            yield "fresh", style, info, who


def queries(batch, who):
    require(who in SEATS and batch in ("old", "fresh"), "unknown subjects")
    if batch == "old":
        return scene.kit.requests(who, 256, True)
    return [
        {
            "day": "4D",
            "mode": "straight",
            "layout": "near",
            "focus": "first",
            "who": who,
            "seed": start + j,
            "control": who == "Ref",
            "blocked": False,
            "plan": "mass",
        }
        for start in FRESH
        for j in range(64)
    ]


def setup(root):
    original, _ = LAB.prepare(root)
    before = {
        who: scene.kit.apply(original["mass", who], who, "travel", "normal")
        for who in SEATS
    }
    runner = LAB.base.seal(root, scene.driver()) / "driver.mjs"
    return before, runner


def run(root, workers, extra=False):
    require(
        not root.exists() and not root.is_relative_to(ROOT), "external workspace only"
    )
    base, runner = setup(root)
    versions = {}
    history = []

    def perform(label, assignment, selected):
        batch, style, info, who = label
        if not selected:
            return []
        if (who, info) not in versions:
            versions[who, info] = scene.shield.version(base[who], info)
        folder = scene.assemble(versions[who, info], style, assignment)
        require(len({r["seed"] for r in selected}) == len(selected), "duplicated seed")
        rows = LAB.stone_days.jobs(
            [*LAB.stone_days.NODE, str(runner), str(folder)], selected, workers, 2
        )
        verify_bundle(folder, folder.name)
        require(
            [r["q"] for r in rows] == selected
            and all(r["rankEligible"] is False for r in rows),
            "changed observations",
        )
        prefix = [batch, style, info, who, assignment]
        name = "-".join(prefix)
        write(root / (name + ".jsonl"), LAB.stone_days.lines(rows))
        history.append([prefix, folder.name, digest(selected), digest(rows)])
        print(name, len(rows), sum(bool(b["probed"]) for b in rows), flush=True)
        return rows

    for label in schedule(extra):
        batch, _style, _info, who = label
        observed = perform(label, "column", queries(batch, who))
        if who == "Cleric" and batch == "old":
            selected = [r["q"] for r in observed if r["probed"]]
            for action in ("patient", "shell"):
                perform(label, action, selected)
    write(
        root / "manifest.json",
        encode(
            {"rankEligible": False, "runner": runner.parent.name, "history": history}
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--extra", action="store_true")
    a = p.parse_args()
    run(a.root.resolve(), a.workers, a.extra)
