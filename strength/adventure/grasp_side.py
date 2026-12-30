"""Post-study sensitivity. Keep the caster's intended arrival unchanged.
The same adjacent square is used across both rulers, without seeing the dragon."""

import argparse
import json
from pathlib import Path

from . import grasp_field as field
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ()
EDITS = ("vigil_relay.mjs",)
CHOICE = HERE / "grasp_adjacent.json"


def protocol():
    return {
        "prior": field.protocol(),
        "script": sha((HERE / "grasp_side.py").read_bytes()),
        "seeds": sha(CHOICE.read_bytes()),
    }


def schedule():
    fresh = json.loads(CHOICE.read_bytes())
    for m, ref, uid, native, cases in field.schedule():
        jobs = [
            v
            for v in cases
            if v[3] in ("direct", "step", "strict")
            and [m, v[1], v[-1]["world"]["seed"]] in fresh
        ]
        yield m, ref, uid, native, jobs


def execute(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not out.exists(),
        "new output",
    )
    out.mkdir(parents=True)
    tag, headers = json.loads((src / "complete.json").read_bytes())
    require(tag == digest(field.protocol()), "different prior")
    eligible = []
    for m, ref, _, engine, pins in headers:
        for i, stamp in enumerate(pins):
            a, b, rows = json.loads((src / f"{engine}-{60*i}.json").read_bytes())
            require([a, b] == stamp and digest(rows) == b, "changed first trip")
            for r in rows:
                if "first" in r and r["after"]["briefing"]["style"] == "usual":
                    p = r["first"]["prior"]
                    eligible.append([m, p["initial"]["roster"][0], p["seed"]])
    require(CHOICE.read_bytes() == encode(sorted(eligible)), "unmatched selection")
    spec = protocol()
    write(out / "plan.json", encode(spec))
    heads = []
    for (m, side, _, native, cases), (g, ref, _, uid, _) in zip(
        schedule(), headers, strict=True
    ):
        require((m, side) == (g, ref), "wrong seat")
        clone(src, out, native)
        files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
        install(
            files,
            "vigil_relay.mjs",
            [
                (
                    "inside ? places[to].slice(0,list.length) :",
                    "inside ? (to===pile?[places[pile][0],[145,110,0]]:places[to].slice(0,list.length)) :",
                )
            ],
        )
        program = seal(out, files)
        stamps = []
        for i in range(0, len(cases), 60):
            jobs = [j[-1] for j in cases[i : i + 60]]
            values = field.base.shared.main.parent.transport.jobs(
                program, jobs, workers
            )
            pair = [digest(jobs), digest(values)]
            write(out / f"{program.name}-{i}.json", encode([*pair, values]))
            stamps.append(pair)
            print(m, side, i + len(jobs), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, side, uid, program.name, stamps])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.out.resolve(), a.workers)
