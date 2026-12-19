"""Question the origin of noise on the holdout only. Replay before deciding."""

import argparse
import json
from pathlib import Path

from . import cove_inspire as song
from . import cove_watch as west
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def extend(files):
    files["cove_hinge.mjs"] = (HERE / "cove_hinge.mjs").read_bytes()
    install(
        files,
        "cove_west.mjs",
        [
            (
                "guards, screen: mode.screen",
                "guards, screen: mode.screen, door:mode.door",
            )
        ],
    )
    install(
        files,
        "cove_attention.mjs",
        [
            (
                "import assert",
                "import {sound,personal} from './cove_hinge.mjs';\nimport assert",
            ),
            ("guards, rule, screen = false", "guards, rule, door, screen = false"),
            (
                "rule.distance(ev.point, guard.point)",
                "rule.distance(ev.origin, guard.point)",
            ),
            (
                "point, area, key, noise, dice, audible, dc, magic",
                "point, area, key, noise, dice, audible, dc, magic,origin:sound(key,point)",
            ),
            (
                "observe({ ...seen, watch,",
                "observe({ ...seen,hears:seen.hears&&personal(ev,door),watch,",
            ),
            (
                "previous && previous.at === at - 6",
                "previous && personal(previous,door) && previous.at === at - 6",
            ),
            (
                "point, area, dc, magic, audible, key: 'look'",
                "point, area, dc, magic, audible, key:'look',origin:audible!==null?previous.origin:point",
            ),
        ],
    )


def batches(probe):
    for m, ref, uid, native, template in west.parents():
        b = []
        for seed in (
            [89251101] if probe else range(song.focus.FRESH, song.focus.FRESH + 32)
        ):
            for door in ("source", "cue"):
                for gift, magic in (
                    (None, False),
                    (None, True),
                    ("reserve", False),
                    ("reserve", True),
                ):
                    j = west.query(template, seed, "working", magic)
                    j["world"]["situation"]["west"].update(door=door, gift=gift)
                    j["policy"]["gift"] = gift
                    b.append(j)
        yield m, ref, uid, native, b


def plan(probe):
    return {
        "pilot": probe,
        "rankEligible": False,
        "parent": digest(song.protocol(False)),
        "code": {
            n: sha((HERE / n).read_bytes()) for n in ("cove_hinge.mjs", "cove_hinge.py")
        },
        "batches": [[m, ref, digest(v)] for m, ref, _, _, v in batches(probe)],
    }


def run(old, path, workers, probe):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(old)
        and not (path / "complete.json").exists(),
        "use a new directory",
    )
    path.mkdir(exist_ok=True, parents=True)
    protocol = plan(probe)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(protocol))
    require((path / "plan.json").read_bytes() == encode(protocol), "changed follow-up")
    recorded = []
    for mode, ref, uid, native, jobs in batches(probe):
        _, engine = song.focus.build(old, path, uid, native)
        files = {
            k: (engine / k).read_bytes() for k in verify_bundle(engine, engine.name)
        }
        song.extend(files)
        extend(files)
        node = west.seal(path, files)
        proofs = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            p = path / f"{node.name}-{i}.json"
            if not p.exists():
                rows = west.driver.jobs(
                    [*west.driver.NODE, str(node / "cove_west_run.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(p, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(p.read_bytes())
            require(
                len(rows) == len(batch) and a == digest(batch) and b == digest(rows),
                "changed entrance",
            )
            proofs.append([a, b])
            print(mode, ref, i + len(rows), flush=True)
        verify_bundle(node, node.name)
        recorded.append([mode, ref, node.name, proofs])
    write(path / "complete.json", encode([digest(protocol), recorded]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.base.resolve(), a.dest.resolve(), a.workers, a.pilot)
