"""Check every mixed opening at the marked door. Keep additional responses separate."""

import argparse
import json
from pathlib import Path

from . import signal_edition as edition
from . import signal_roster as roster
from . import signal_sight as sight
from . import signal_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32

NEW = edition.NEW
EDITS = (*edition.EDITS, "cove_attention.mjs")
CONTACTS = (
    ("plain", 316412012),
    ("plain", 326412017),
    ("plain", 326412024),
    ("aura", 326412017),
)


def schedule(src):
    for m, uid, native, group in roster.schedule(src):
        rows = []
        for role, plan, label, team, ctx, q in group:
            if team != "mixed":
                continue
            rows.append((role, plan, label, team, "gate", q))
            seed = q["world"]["seed"]
            if m == "square" and (plan, seed) in CONTACTS:
                for alt in trials.ARMS:
                    if alt not in trials.MIX and alt != label:
                        job = trials.request(q, role, plan, team, ctx, seed, alt)
                        rows.append((role, plan, alt, team, "gate", job))
        yield m, uid, native, rows


def protocol():
    return {
        "parent": digest(roster.protocol()),
        "door": digest(sight.protocol()),
        "implementation": sha(Path(__file__).read_bytes()),
        "cases": CONTACTS,
    }


def build(src, uid, out):
    parent = edition.build(src, uid, out)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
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
    for m, uid, native, group in schedule(src):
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
