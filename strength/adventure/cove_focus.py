"""Second, predeclared test on actions, not an arbitrary view width.
Use the same mechanism for the strict watch and active hearing response."""

import argparse
import json
from pathlib import Path

from . import cove_watch as start
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

# All seeds retained. The third block has not been used to choose a rule.
FRESH = 195733001
CONFIG = [
    ("posted", False, False, False, False),
    ("posted", True, False, False, False),
    ("working", False, False, False, False),
    ("working", True, False, False, False),
    ("working", False, False, True, False),
    ("working", False, True, False, True),
    ("wider", False, True, False, True),
]
FOLLOW = [
    *CONFIG,
    ("absorbed", False, False, False, False),
    ("absorbed", True, False, False, False),
    ("listen", False, False, False, False),
]


def add(files):
    files["cove_focus.mjs"] = (HERE / "cove_focus.mjs").read_bytes()
    install(
        files,
        "cove_attention.mjs",
        [
            (
                "import assert",
                "import {decideWatch,stayedAtFixture} from './cove_focus.mjs';\nimport assert",
            ),
            (
                "['strict', 'usual', 'passive', 'absorbed', 'listen', 'wider']",
                "['posted','working','absorbed','listen','wider']",
            ),
            ("['usual', 'listen', 'wider'].includes(table)", "table!=='absorbed'"),
            (
                "const watch = table === 'strict' && g.id === 'assassin';",
                "const watch=decideWatch({table,g,now:at,key,lastLook:looks.at(-1)});",
            ),
            (
                "const direct = cue.aimed && cue.feature === area && view.view && view.visible;",
                "const direct=table==='wider'?cue.aimed&&cue.feature===area&&view.view&&view.visible:stayedAtFixture({cue,point,...view});",
            ),
        ],
    )


def batches(probe=False):
    for m, ref, uid, native, q in start.parents():
        jobs = []
        sections = (
            [(89251101, 1, FOLLOW)]
            if probe
            else [(s, start.SIZE, CONFIG) for s in start.SAMPLES]
            + [(FRESH, 32, FOLLOW)]
        )
        for first, count, group in sections:
            for seed in range(first, first + count):
                for cfg in group:
                    jobs.append(start.query(q, seed, *cfg))
        yield m, ref, uid, native, jobs


def plan(probe):
    return {
        "pilot": probe,
        "rankEligible": False,
        "prior": digest(start.protocol(False)),
        "code": {
            n: sha((HERE / n).read_bytes()) for n in ("cove_focus.mjs", "cove_focus.py")
        },
        "blocks": [[m, ref, digest(jobs)] for m, ref, _, _, jobs in batches(probe)],
    }


def build(base, path, uid, native):
    parent = start.build(base, path, uid, native)
    manifest = verify_bundle(parent, parent.name)
    files = {n: (parent / n).read_bytes() for n in manifest}
    add(files)
    return parent, start.seal(path, files)


def run(base, path, workers, probe):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(base)
        and not (path / "complete.json").exists(),
        "fresh run",
    )
    path.mkdir(exist_ok=True, parents=True)
    protocol = plan(probe)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(protocol))
    require((path / "plan.json").read_bytes() == encode(protocol), "changed plans")
    finished = []
    for m, ref, uid, native, jobs in batches(probe):
        parent, engine = build(base, path, uid, native)
        seals = []
        for i in range(0, len(jobs), 64):
            part = path / f"{engine.name}-{i}.json"
            batch = jobs[i : i + 64]
            if not part.exists():
                rows = start.driver.jobs(
                    [*start.driver.NODE, str(engine / "cove_west_run.mjs")],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(part.read_bytes())
            require(
                len(rows) == len(batch) and digest(batch) == a and digest(rows) == b,
                "different task or answer",
            )
            seals.append([a, b])
            print(m, ref, i + len(rows), flush=True)
        require(parent.name != engine.name, "unchanged response")
        verify_bundle(engine, engine.name)
        finished.append([m, ref, engine.name, seals])
    write(path / "complete.json", encode([digest(protocol), finished]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    run(o.base.resolve(), o.work.resolve(), o.workers, o.pilot)
