"""Pair on a single donated die. Use all ten faces on two diagnostic
openings only; never count those repetitions as new adventures."""

import argparse
import json
from pathlib import Path

from . import cove_inspire as song
from . import cove_watch as west
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EXAMPLES = (195733027, 195732006)


def bind(files):
    install(
        files,
        "storm.mjs",
        [
            (
                "plan:situation.west.gift,clock",
                "plan:situation.west.gift,clock,donation:situation.west.donation",
            )
        ],
    )
    install(
        files,
        "cove_inspire.mjs",
        [
            (
                "export function encouragement({",
                "export function encouragement({donation,",
            ),
            (
                "const die = face(seed, 'inspiration/' + roll.skill, n, gift.die);",
                """// Consult the concealed die only after the decision to spend it.
    const die=donation===0?face(seed,'first-gift',1,gift.die):donation;
    assert.ok(Number.isInteger(die)&&die>=1&&die<=gift.die);""",
            ),
        ],
    )


def schedule(probe=False):
    choices = [
        (s, 0, p)
        for s in range(song.focus.FRESH, song.focus.FRESH + 32)
        for p in ("first", "reserve", "tools")
    ]
    choices.extend(
        (s, f, p) for s in EXAMPLES for f in range(1, 11) for p in ("first", "reserve")
    )
    for mode, ref, base, native, template in west.parents():
        jobs = []
        for seed, die, order in (choices[:3] + choices[-2:] if probe else choices):
            q = west.query(template, seed, "working")
            q["world"]["situation"]["west"].update(gift=order, donation=die)
            q["policy"]["gift"] = order
            jobs.append(q)
        yield mode, ref, base, native, jobs


def plan(probe=False):
    return {
        "pilot": probe,
        "rankEligible": False,
        "parent": digest(song.protocol(False)),
        "code": sha((HERE / "cove_credit.py").read_bytes()),
        "batches": [[m, ref, digest(j)] for m, ref, _, _, j in schedule(probe)],
    }


def run(source, path, probe, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(source)
        and not (path / "complete.json").exists(),
        "new target",
    )
    path.mkdir(parents=True, exist_ok=True)
    protocol = plan(probe)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(protocol))
    require((path / "plan.json").read_bytes() == encode(protocol), "changed study")
    records = []
    for m, ref, base, native, jobs in schedule(probe):
        _, engine = song.focus.build(source, path, base, native)
        files = {
            k: (engine / k).read_bytes() for k in verify_bundle(engine, engine.name)
        }
        song.extend(files)
        bind(files)
        node = west.seal(path, files)
        pins = []
        for i in range(0, len(jobs), 68):
            batch = jobs[i : i + 68]
            f = path / f"{node.name}-{i}.json"
            if not f.exists():
                rows = west.driver.jobs(
                    [*west.driver.NODE, str(node / "cove_west_run.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(f, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(f.read_bytes())
            require(
                len(rows) == len(batch) and a == digest(batch) and b == digest(rows),
                "different roll",
            )
            pins.append([a, b])
            print(m, ref, i + len(rows), flush=True)
        verify_bundle(node, node.name)
        records.append([m, ref, node.name, pins])
    write(path / "complete.json", encode([digest(protocol), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    run(o.base.resolve(), o.work.resolve(), o.pilot, o.workers)
