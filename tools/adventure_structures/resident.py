"""Real 2E receipts. Change only the partition across physical processes."""

import dataclasses
import json
import sys
from pathlib import Path

import cases
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode

PROOF = "624eb26f366c22a1b139b984c3a1b742896f7625b48a72739533a527ea10cca9"


def run(cache, src, destination, method, workers):
    require(
        method in ("fast", "map", "reverse") and 1 <= workers <= 52, "unknown strategy"
    )
    cases.restrict(destination)
    destination.mkdir()
    for k in ["index.json", "2E.mjs"]:
        (destination / k).write_bytes((src / k).read_bytes())
    # Keep the verified program version, even if a coordinator moves a test
    # to another physical core. Each process receives different openings.
    from strength.adventure.aid_edition import seal

    from strength.adventure.verified_bytes import read_edition as opened

    root = destination / "programs"
    root.mkdir()
    for path in (src / "programs").iterdir():
        require(seal(root, opened(path)).name == path.name, "bundle changed")
    invoke = cases.run_jobs
    measurements = []

    def group(jobs, n):
        require(
            len(jobs) == 52
            and len({tuple(j.argv[:-1]) for j in jobs}) == 1
            and all(j.env == jobs[0].env for j in jobs),
            "different versions",
        )
        combined = []
        for i in range(workers):
            items = jobs[i::workers]
            data = [test for j in items for test in json.loads(j.argv[-1])]
            combined.append(
                dataclasses.replace(
                    items[0], argv=[*items[0].argv[:-1], encode(data).decode()]
                )
            )
        result = invoke(combined, n)
        for r, j in zip(result, combined, strict=True):
            lines = [json.loads(v) for v in r.stdout.splitlines()]
            entries = [row for row in lines if "rates" in row]
            require(
                len(entries) == len(json.loads(j.argv[-1])),
                ("incomplete worker", r.stderr.decode(errors="replace")[-450:]),
            )
            measurements.append(
                {
                    "elapsed": r.elapsed,
                    "work": [
                        {"ms": v["ms"], "rates": v["rates"], "cut": v.get("cut")}
                        for v in entries
                    ],
                }
            )
        return result

    cases.run_jobs = group
    try:
        report = cases.run(cache, destination, "2E", method)
    finally:
        cases.run_jobs = invoke
    require(report["proof"] == PROOF and report["count"] == 104, "event mismatch")
    (destination / "rates.json").write_bytes(
        encode({"workers": workers, "report": report, "processes": measurements})
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4], int(sys.argv[5]))
