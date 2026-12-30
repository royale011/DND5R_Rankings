"""New, sealed from the same day before the western intersection.  No
old path is accepted as a substitute for movement under the plank."""

import argparse
import json
from pathlib import Path

from . import treasury_edition as edition
from . import treasury_transport as receipts
from . import treasury_trials as trials
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FILES = ("treasury_approach.mjs", "treasury_approach.json")
EDITS = ("cove_routes.json", "cove_west.mjs")


def add(files):
    files.update({k: (HERE / k).read_bytes() for k in FILES})
    coords = json.loads(files["cove_routes.json"])
    coords["paths"]["west"] = json.loads(files["treasury_approach.json"])["west"]
    files["cove_routes.json"] = encode(coords)
    s = files["cove_west.mjs"].decode()
    before = s.index("    if (op === 'move' && ['B1', 'B2']")
    end = s.index("    if ((i>=0", before)
    install(
        files,
        "cove_west.mjs",
        [
            (
                "import { attention }",
                "import {approach} from './treasury_approach.mjs';\nimport { attention }",
            ),
            (
                "  const room = attention(",
                "  const approachLog=approach(rule,seed,points,start);\n  const room = attention(",
            ),
            (
                s[before:end],
                """    if(op==='move'&&i>=0&&i<start){
      const stopAt=approachLog.visit(i,clock(),outbound,hidden.get(G)?.dc,magic());
      if(stopAt){found(stopAt);return;}
    }
""",
            ),
            (
                "report: () => ({ veil, west",
                "report: () => ({ approach:approachLog.report(),veil, west",
            ),
        ],
    )


def build(source, path, uid, native):
    baseline = edition.build(source, path, uid, native)
    files = {
        k: (baseline / k).read_bytes() for k in verify_bundle(baseline, baseline.name)
    }
    add(files)
    return edition.seal(path, files)


def plan():
    return {
        "rankEligible": False,
        "source": digest(trials.plan()),
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (*FILES, "treasury_basin.py", "treasury_transport.py")
        },
    }


def run(source, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(source)
        and not (path / "complete.json").exists(),
        "fresh area",
    )
    path.mkdir(exist_ok=True, parents=True)
    spec = plan()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(spec))
    require((path / "plan.json").read_bytes() == encode(spec), "changed protocol")
    output = []
    programs = {}
    controls = {}
    groups = list(trials.schedule())

    def play(phase, m, ref, requests):
        home = programs[m, ref]
        allrows = []
        pins = []
        for i in range(0, len(requests), 64):
            jobs = requests[i : i + 64]
            part = path / f"{phase}-{home.name}-{i}.json"
            if not part.exists():
                rows = receipts.jobs(home, jobs, workers)
                write(part, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(part.read_bytes())
            require(
                len(rows) == len(jobs) and digest(jobs) == a and digest(rows) == b,
                "unverified state",
            )
            pins.append([a, b])
            allrows.extend(rows)
            print(phase, m, ref, len(allrows), len(requests), flush=True)
        verify_bundle(home, home.name)
        output.append([phase, m, ref, home.name, pins])
        return allrows

    for m, ref, uid, native, jobs in groups:
        programs[m, ref] = build(source, path, uid, native)
        controls[m, ref] = play(
            "base", m, ref, [trials.declare(q, "stay") for q in jobs]
        )
    for m, ref, _, _, cases in trials.conditions(groups, controls):
        play("move", m, ref, [q for _, q in cases])
    write(path / "complete.json", encode([digest(spec), output]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    o = p.parse_args()
    run(o.base.resolve(), o.work.resolve(), o.workers)
