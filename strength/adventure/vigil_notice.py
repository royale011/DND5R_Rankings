"""Matched sensitivity check: remove only the later draw/drop observation.
An actor seeing the initial reach keeps that evidence. No state is rewound."""

import argparse
import json
from pathlib import Path

from . import vigil_trials as main
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def choose(cases):
    for arm, mode, q, r in main.batch(cases):
        if mode not in ("secure", "oracle"):
            continue
        if r["after"]["end"]["gems"][1][1] == "B13-hoard":
            continue
        yield arm, mode, q, r


def run(src, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "new output")
    out.mkdir(parents=True)
    headers = json.loads((src / "complete.json").read_bytes())[1]
    native = next(main.parent.edge.study.run.parent.batches(False))[3]
    clone(src, out, native)
    heads = []
    for (m, u, cases), (g, up, uid, stamps) in zip(main.groups(), headers, strict=True):
        require((m, u) == (g, up), "wrong actors")
        files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
        install(
            files,
            "vigil_response.mjs",
            [
                (
                    "    for (const e of notices)\n      if (e.visible) seen.push({ at: e.at, kind: 'gem', event: e.event, point: e.point });",
                    """    // Pressure only. The geometry stays on the referee's log. The
    // dragon missed the movement while dealing with the other intruders.""",
                )
            ],
        )
        engine = seal(out, files)
        jobs = [q for _, _, q, _ in choose(cases)]
        rows = main.parent.transport.jobs(engine, jobs, workers)
        verify_bundle(engine, engine.name)
        a, b = digest(jobs), digest(rows)
        write(out / f"{engine.name}-0.json", encode([a, b, rows]))
        heads.append([m, uid, engine.name, [[a, b]]])
        print(m, len(rows), flush=True)
    write(
        out / "complete.json",
        encode([sha((HERE / "vigil_notice.py").read_bytes()), heads]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers)
