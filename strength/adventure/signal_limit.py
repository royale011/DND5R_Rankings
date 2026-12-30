"""Test two observation points on an agreed path. Pursue farther only after a sighting."""

import argparse
import json
from pathlib import Path

from . import signal_gate as gate
from . import signal_restore as reset
from . import signal_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32


NEW = reset.NEW
EDITS = (*reset.EDITS, "cove_attention.mjs")
LIMITS = {"lip": 110, "corner": 100, "covered-lip": 110}


def schedule(src):
    for regular, extra in zip(trials.schedule(src), gate.schedule(src), strict=True):
        m, uid, native, group = regular
        require(extra[:3] == regular[:3], "cannot mix crews")
        rows = []
        for role, plan, label, team, ctx, req in group + extra[-1]:
            if label != "code":
                continue
            seed = req["world"]["seed"]
            if ctx == "gate" and not (m == "square" and (plan, seed) in gate.CONTACTS):
                continue
            for name, limit in LIMITS.items():
                if name == "covered-lip" and team != "fixed":
                    continue
                q = trials.request(
                    req,
                    role,
                    plan,
                    team,
                    ctx,
                    seed,
                    "cloak" if name == "covered-lip" else "code",
                )
                cfg = q["world"]["situation"]
                cfg["west"]["frame"] = ctx == "gate"
                cfg["signal"]["boundary"] = limit
                rows.append((role, plan, name, team, ctx, q))
        yield m, uid, native, rows


def protocol():
    return {
        "reset": digest(reset.protocol()),
        "gate": digest(gate.protocol()),
        "file": sha(Path(__file__).read_bytes()),
        "limits": LIMITS,
    }


def party_bytes():
    name = "signal_party.mjs"
    parts = {name: (reset.HERE / name).read_bytes()}
    install(
        parts,
        name,
        [
            (
                "if (loc(R) <= 60 && known === null)",
                "if (loc(R) <= cfg.boundary && known === null)",
            ),
            (
                "bark.push({ op: 'limit', at: clock(), from: loc(R) });\n        return;",
                "bark.push({ op: 'limit', at: clock(), from: loc(R) });\n        approach=false; heading=1; return move(v,R,1);",
            ),
        ],
    )
    return parts[name]


def build(src, uid, out):
    parent = reset.build(src, uid, out)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    files["signal_party.mjs"] = party_bytes()
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "const renewal=reset(s,world.seed);",
                """const renewal=(final[2].con!=='Invisibility'||rescue?.aid.bark.some(x=>x.op==='veil'))?reset(s,world.seed):null;""",
            )
        ],
    )
    install(
        files,
        "cove_west.mjs",
        [
            (
                "attention({ seed, table:",
                "attention({ frameDoor:mode.frame, seed, table:",
            )
        ],
    )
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
                """    const frame=frameDoor&&ev.point[0]===300&&ev.point[1]===230&&ev.point[2]===0;
    const view = (!frame||clear(guard.point,ev.point))&&(ev.area""",
            ),
        ],
    )
    install(
        files,
        "cove_attention.mjs",
        [("function attention({", "function attention({frameDoor,")],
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
