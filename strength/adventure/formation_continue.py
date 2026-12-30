"""Continue through the actual 1E cap or 3A deadline. Timeouts remain unknown."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_trials as trials
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

CODE = Path(__file__).with_name("formation_continue.mjs")


def source(root, q):
    return json.loads((root / "proof" / q["site"] / (digest(q) + ".json")).read_bytes())


def check(q, arm, record, previous):
    prefix = record["prefix"]
    ref = previous["rows"][arm]
    require(
        not record["rankEligible"]
        and record["q"] == q | {"arm": arm}
        and prefix["ledger"] == ref["order"]
        and all(
            prefix[name] == ref["evidence"][name]
            for name in ("actors", "at", "history")
        ),
        "unmatched active state",
    )
    result = record["summary"]
    require(
        result["at"] >= prefix["at"]
        and all(
            s[0] == before[0]
            and (not before[2] or s[2])
            and all(0 <= y <= x for x, y in zip(before[-1], s[-1], strict=True))
            for before, s in zip(prefix["actors"], result["actors"], strict=True)
        ),
        "invented recovery",
    )


def run(root, site, n, limit):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and site in ("1E", "3A")
        and 1 <= n <= 16,
        "external",
    )
    folder = root / "later" / site
    folder.mkdir(exist_ok=True, parents=True)
    jobs = []
    index = {}
    for q in trials.inputs(site):
        prev = source(root, q)
        code = prev["codes"][1]
        program = root / "units" / code
        verify_bundle(program, code)
        for arm in ("single", "post"):
            query = q | {"arm": arm}
            key = digest(query)
            f = folder / (key + ".json")
            if f.exists():
                row = json.loads(f.read_bytes())
                check(q, arm, row, prev)
                require(
                    row["runner"] == digest(CODE.read_text()), "different continuation"
                )
                continue
            index[key] = (f, q, arm, prev)
            jobs.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(CODE),
                        site,
                        str(program),
                        json.dumps(query),
                    ],
                    timeout=800,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    if limit:
        jobs = jobs[:limit]
    failed = []
    for v in run_jobs(jobs, n):
        f, q, a, p = index[v.key]
        if v.timed_out or v.error or v.exitcode or v.stdout_truncated:
            failed.append([q, a, v.stderr.decode(errors="replace")[:1950]])
            continue
        row = json.loads(v.stdout)
        check(q, a, row, p)
        with f.open("xb") as out:
            out.write(encode(row | {"runner": digest(CODE.read_text())}))
    require(not failed, str(failed[:1]))
    print(site, len(jobs), "ok")


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        sys.argv[2],
        int(sys.argv[3]),
        int(sys.argv[4]) if len(sys.argv) > 4 else 0,
    )
