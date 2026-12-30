"""A four-person, continuous approach, with live gates after the first interview."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import handoff_vault
from .chain_catalog import require
from .validation import digest, encode

HERE = Path(__file__).parent
JS = HERE / "handoff_vault.mjs"
MODES = ("guide", "voice", "key", "relieve", "solo")


def plans():
    for level in (9, 10):
        for seed in (*range(1, 33), *range(310001, 310033)):
            for kind in MODES:
                yield dict(level=level, seed=seed, kind=kind)


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    out = root / "2E"
    out.mkdir(exist_ok=True, parents=True)
    address = handoff_vault.build(root / "vault")
    source = digest(JS.read_text())
    jobs = []
    before = {}
    for q in plans():
        key = digest(q)
        dest = out / (key + ".json")
        if dest.exists():
            a = json.loads(dest.read_bytes())
            require(
                a["q"] == q and a["code"] == address.name and a["driver"] == source,
                "stale receipt",
            )
        else:
            before[key] = (q, dest)
            jobs.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(JS),
                        str(address),
                        json.dumps([q]),
                    ],
                    timeout=90,
                )
            )
    print("pending", len(jobs), flush=True)
    for i in range(0, len(jobs), 3 * n):
        failures = []
        for r in run_jobs(jobs[i : i + n * 3], n):
            q, dest = before[r.key]
            if r.error or r.exitcode or r.stdout_truncated or r.timed_out:
                failures.append([q, r.error, r.stderr.decode(errors="replace")[:460]])
                continue
            a = json.loads(r.stdout)
            require(a["q"] == q and a["rankEligible"] is False, "wrong trial")
            with dest.open("xb") as f:
                f.write(encode(a | dict(code=address.name, driver=source)))
        print(i, len(failures), failures[:1], flush=True)
        require(not failures, "trial failed")


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
