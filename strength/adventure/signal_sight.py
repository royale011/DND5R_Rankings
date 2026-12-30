"""Keep both rulers. Change only sight of the Guide on the B6 lock square."""

import argparse
import json
from pathlib import Path

from . import signal_crew as crew
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
NEW = ()
EDITS = (*crew.EDITS, "cove_attention.mjs")
CASES = (("Ref", "plain"), ("Ref", "fixed"), ("Druid", "plain"), ("Druid", "aura"))


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    crew.apply(files)
    install(
        files,
        "cove_attention.mjs",
        [
            (
                "import {decideWatch,",
                "import {clear}from './dens_board.mjs';\nimport {decideWatch,",
            ),
            (
                "    const view = (ev.area",
                """    const frame=ev.point[0]===300&&ev.point[1]===230&&ev.point[2]===0;
    const view = (!frame||clear(guard.point,ev.point))&&(ev.area""",
            ),
        ],
    )
    return seal(out, files)


def schedule():
    for m, uid, native, rows in crew.schedule():
        yield (
            m,
            uid,
            native,
            [
                (role, name, "sight", q)
                for role, name, _, q in rows
                if (role, name) in CASES
            ],
        )


def protocol():
    return {
        "source": digest(crew.protocol()),
        "groups": CASES,
        "file": sha((HERE / "signal_sight.py").read_bytes()),
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output required",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed inputs")
    heads = []
    for m, uid, native, group in schedule():
        clone(src, out, native)
        app = build(src, uid, out)
        pins = []
        for i in range(0, len(group), STRIDE):
            q = [x[-1] for x in group[i : i + STRIDE]]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rs = jobs(app, q, workers)
                write(file, encode([digest(q), digest(rs), rs]))
            a, b, r = json.loads(file.read_bytes())
            require(
                a == digest(q) and b == digest(r) and len(r) == len(q), "broken chunk"
            )
            pins.append([a, b])
            print(m, i + len(q), len(group), flush=True)
        verify_bundle(app, app.name)
        heads.append([m, uid, native, app.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("src", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    a = parser.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers)
