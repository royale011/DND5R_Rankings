"""Withhold the reinforcement signal until an actual visible collapse.
The overdue rule, caster, spells, first-party approach and dice do not change."""

import argparse
import json
from pathlib import Path

from . import perch_watch as watch
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def plans(prior, heads):
    for (m, uid, jobs), (key, parent, engine, _) in zip(
        watch.batches(prior), heads, strict=True
    ):
        require((m, uid) == (key, parent), "changed encounter")
        yield m, engine, [
            (k, "down", q, r) for k, t, q, r in jobs if k == "edge" and t == "standard"
        ]


def protocol(groups):
    return {
        "rankEligible": False,
        "code": sha((HERE / "perch_signal.py").read_bytes()),
        "groups": [
            [m, u, digest([[k, t, q] for k, t, q, _ in rows])] for m, u, rows in groups
        ],
    }


def execute(base, source, out, workers):
    require(
        not out.exists() and not out.is_relative_to(ROOT),
        "external destination required",
    )
    out.mkdir(parents=True)
    earlier = json.loads((base / "complete.json").read_bytes())[1]
    current = json.loads((source / "complete.json").read_bytes())[1]
    groups = list(plans(earlier, current))
    plan = protocol(groups)
    write(out / "plan.json", encode(plan))
    headers = []
    native = next(watch.earlier.edge.study.run.parent.batches(False))[3]
    clone(source, out, native)
    for m, uid, rows in groups:
        files = {
            k: (source / uid / k).read_bytes() for k in verify_bundle(source / uid, uid)
        }
        install(
            files,
            "contest_day.mjs",
            [
                ("const [,,kind,id,,amount]=tape[i];", "const [,,kind,id]=tape[i];"),
                (
                    "if(kind!=='hit'||![pilot,scout].includes(id)||amount<=0)continue;",
                    "if(kind!=='down'||![pilot,scout].includes(id))continue;",
                ),
            ],
        )
        engine = seal(out, files)
        pins = []
        if rows:
            jobs = [q for _, _, q, _ in rows]
            results = watch.earlier.transport.jobs(engine, jobs, workers)
            for v, (_, _, _, prior) in zip(results, rows, strict=True):
                require(
                    v["prior"]
                    == watch.begin(prior, v["prior"]["initial"]["prior"], "standard"),
                    "changed dispatch premise",
                )
            pins.append([digest(jobs), digest(results)])
            write(out / f"{engine.name}-0.json", encode([*pins[0], results]))
        headers.append([m, uid, engine.name, pins])
    write(out / "complete.json", encode([digest(plan), headers]))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    for key in ("base", "source", "out"):
        a.add_argument(key, type=Path)
    a.add_argument("--workers", type=int, default=1)
    args = a.parse_args()
    execute(
        args.base.resolve(), args.source.resolve(), args.out.resolve(), args.workers
    )
