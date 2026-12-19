"""Rebuild the source-checked cave. Only observable turns can offer a new carrier."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import seagrow_blackout as sim
from . import seagrow_blackout_report as prior
from .aid_edition import seal
from .chain_catalog import require
from .cove_eye_edition import install
from .live_pilot import encode

HERE = Path(__file__).parent
PLANS = ("prior", "line", "guard", "step")


def build(root, parent, plan):
    require(plan in PLANS, "unknown rescue policy")
    body = sim.aftermath_edition.files(parent)
    body["adventure/relief_cave.mjs"] = (HERE / "relief_cave.mjs").read_bytes()
    install(
        body,
        sim.TURNS,
        [
            (
                "import {transport}",
                f"import {{offer,take}} from './relief_cave.mjs';\nconst assignmentPolicy='{plan}';\nimport {{transport}}",
            ),
            (
                "    const intent=intention(v,{mode:response,tow:[...assignment],blocked});",
                (HERE / "relief_cave.inc").read_text().rstrip(),
            ),
        ],
    )
    return seal(root, body).name


def prepare(root, base):
    root = root.resolve()
    base = base.resolve()
    require(not root.is_relative_to(ROOT) and not base.is_relative_to(ROOT), "external workspace only")
    root.mkdir()
    previous = json.loads((base / "openings.json").read_bytes())
    records = sim.inputs()
    require(previous == {"records": records, "paths": prior.PATHS, "refs": sim.evidence()}, "wrong upstream")
    paths = {}
    for name, key in prior.PATHS.items():
        sim.field_edition.verify(base / key)
        paths[name] = {k: build(root, base / key, k) for k in PLANS}
    (root / "cases.json").write_bytes(encode({"records": records, "paths": paths}))
    return paths


def run(root, n):
    jobs = [
        Job(
            str(i),
            ("node", "--v8-pool-size=1", str(HERE / "relief_driver.mjs"), str(root), str(i), str(n)),
            timeout=3600,
        )
        for i in range(n)
    ]
    for j in run_jobs(jobs, n):
        require(j.exitcode == 0, str(j.stderr[-790:]))
        print(j.key, "ok", flush=True)


if __name__ == "__main__":
    parent, folder = map(Path, sys.argv[1:3])
    prepare(folder, parent)
    run(folder, int(sys.argv[3]))
