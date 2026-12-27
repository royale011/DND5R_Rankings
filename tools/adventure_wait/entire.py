"""Re-evaluate 23 conditions on both editions. Resume only complete, source-bound groups."""

import json
import os
import sys
import tempfile
from pathlib import Path

import cove

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

OLD = ROOT / "docs/work-notes/adventure-policy-evidence/missions-20261213"


def historical():
    sheet = json.loads((OLD / "2D.json").read_bytes())
    truth = [json.loads(v) for v in (OLD / "2D.jsonl").read_bytes().splitlines()]
    require(
        len(truth) == sheet["count"] == 1472
        and sheet["plan"] == cove.cove.plan()
        and digest(truth) == sheet["observations"],
        "different trial",
    )
    return sheet, truth


def once(path, body):
    require(not path.is_symlink(), "symlink")
    if path.is_file():
        require(path.read_bytes() == body, "changed record")
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(body)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(f.name, path)
    finally:
        Path(f.name).unlink()


def portion(code, main, native, start, cases, work):
    key = digest([main.name, native.name, checksum(code), start, cases])
    path = work / (key + ".block")
    if path.is_file():
        require(not path.is_symlink(), "linked chunk")
        prior = json.loads(path.read_bytes())
        require(
            prior["key"] == key and prior["digest"] == digest(prior["results"]), "changed group"
        )
        return prior["results"]
    jobs = [
        Job(
            str(i),
            [
                "node",
                "--v8-pool-size=1",
                str(code),
                str(main),
                encode(cases[i : i + 4]).decode(),
                native.name,
            ],
            timeout=220,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i in range(0, len(cases), 4)
    ]
    results = []
    for q in run_jobs(jobs, 16):
        require(
            not q.error
            and not q.timed_out
            and not q.stdout_truncated
            and q.exitcode == 0
            and int(q.key) == len(results),
            (q.key, q.stderr.decode(errors="replace")[-450:]),
        )
        parts = list(map(json.loads, q.stdout.splitlines()))
        require(len(parts) == 8, "missing trials")
        results.extend(zip(parts[::2], parts[1::2], strict=True))
    for j, (proof, trial) in enumerate(results):
        require(type(proof[0]) is int and proof[0] > 0 and len(proof[1]) == 64, "event digest")
        cove.cove.check(cases[j], trial)
    once(path, encode({"key": key, "digest": digest(results), "results": results}))
    return results


def run(base, work, which):
    p = cove.cove
    sheet, truth = historical()
    cases = p.cases()
    require(
        which in ("direct", "trial") and not work.resolve().is_relative_to(ROOT.resolve()),
        "external workspace",
    )
    work.mkdir(parents=True, exist_ok=True)
    require(not (work / "witness.mjs").is_symlink(), "linked driver")
    candidate = cove.build(base, work)
    code = cove.witness(work)
    main, native = candidate if which == "trial" else (base / p.ADDRESS, base / p.NATIVE)
    for edition in (main, native):
        verify_bundle(edition, edition.name)
    rows = []
    stamps = []
    for n in range(0, len(cases), 128):
        batch = cases[n : n + 128]
        result = portion(code, main, native, n, batch, work)
        require(len(result) == len(batch), "lost trials")
        for proof, trial in result:
            idx = len(rows)
            require(p.check(cases[idx], trial) == truth[idx], ("changed proof", idx))
            rows.append(trial)
            stamps.append(proof)
        print(main.name[:6], len(rows), flush=True)
    table, actual = p.summarize(rows)
    require(encode(table) == encode(sheet) and actual == truth, "changed itinerary")
    record = {
        "program": main.name,
        "backend": native.name,
        "verdict": digest(actual),
        "events": stamps,
        "result": digest(rows),
    }
    once(work / (which + ".json"), encode(record))
    if (work / "trial.json").exists() and (work / "direct.json").exists():
        attempts = [
            json.loads((work / (name + ".json")).read_bytes()) for name in ("trial", "direct")
        ]
        require(
            [r["program"] for r in attempts] == [candidate[0].name, p.ADDRESS]
            and [r["backend"] for r in attempts] == [candidate[1].name, p.NATIVE],
            "incorrect pair",
        )
        require(
            all(attempts[0][k] == attempts[1][k] for k in ("events", "verdict", "result")),
            "event mismatch",
        )
        once(
            work / "review.json",
            encode({"rankEligible": False, "driver": checksum(code), "attempts": attempts}),
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
