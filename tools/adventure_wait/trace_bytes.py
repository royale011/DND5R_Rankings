"""Optional memory-only comparison, including original audit reconstitution."""

import json
import sys
from pathlib import Path

import compare
import quiet

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def run(base, out, guided):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "external results"
    )
    engine = quiet.build(base, out)
    code = quiet.driver(True)
    code = code.replace(
        "const {waiting}=await load('idle');", "const {waiting,replayEvents}=await load('idle');"
    )
    code = code.replace(
        "const start=performance.now();",
        "const {measure}=await import("
        + json.dumps((HERE / "wire.mjs").as_uri())
        + ");const start=performance.now();",
    )
    code = code.replace(
        "console.log(JSON.stringify({count:records.length",
        "console.log(JSON.stringify(measure(records,stats.spans,replayEvents)));console.log(JSON.stringify({count:records.length",
    )
    code = code.replace(
        "console.log(JSON.stringify({spec,...evidence,examination,treatment,rankEligible:false}));",
        "",
    )
    path = out / "store.mjs"
    path.write_text(code)
    expected = json.loads((compare.PUBLIC / "events.json").read_bytes())["thin"]["rows"]
    refs = compare.load(guided)
    jobs = [
        Job(
            str(i),
            ["node", "--v8-pool-size=1", str(path), str(engine), json.dumps(refs[i]["spec"])],
            timeout=240,
            env={"CONTACT_CONTROL": "continue"},
        )
        for i in range(0, len(refs), 2)
    ]
    results = run_jobs(jobs, 8)
    rows = []
    for i, q in enumerate(results):
        require(
            not q.error and not q.stdout_truncated and q.exitcode == 0,
            (i, q.stderr.decode(errors="replace")[-510:]),
        )
        records = [json.loads(v) for v in q.stdout.splitlines()]
        require(len(records) == 5, "different comparison size")
        for m in (0, 1):
            ix = 2 * i + m
            require(records[m * 2 + 1] == expected[ix][3][0], "changed native proof")
            rows.append(records[m * 2])
    totals = {
        k: sum(r[k] for r in rows) for k in ("records", "raw", "packed", "direct", "stored", "best")
    }
    print(totals)
    (out / "storage.json").write_bytes(
        encode({"rankEligible": False, "engine": engine.name, "rows": rows, "totals": totals})
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
