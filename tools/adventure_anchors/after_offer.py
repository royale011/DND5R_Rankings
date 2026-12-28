"""Simulate each offer, then charge equal continuations only once per matching history."""

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import bridge
import procession

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum


def script(src, folder):
    script = bridge.driver(folder / "proof.mjs", src, True)
    opening = (
        script.read_text()
        .split("function replay(q)")[0]
        .replace("const {driveColumn}=", "const {chooseColumn}=")
    )
    body = (src / "evacuation_column_policy.mjs").read_text()
    loop = body[body.index("export function driveColumn") : body.index("if(process.argv[1]")]
    require(loop.count("    a.advance(t);") == 1, "new policy step")
    loop = loop.replace("export function driveColumn", "function* schedule").replace(
        "    a.advance(t);", "    a.advance(t);if(t===end-9600+36)yield [t,end,Array.from(busy)];"
    )
    file = folder / "run.mjs"
    file.write_text(opening + loop + (bridge.HERE / "schedule.inc").read_text())
    return file


def family():
    d = defaultdict(list)
    for key in bridge.BASE:
        for q in bridge.requests():
            d[key, q["feet"], q["term"], q["spokesperson"]].append(q)
    return d


def run(root, reference, dst):
    require(
        not dst.resolve().is_relative_to(ROOT.resolve()) and not dst.exists(),
        "fresh external output",
    )
    dst.mkdir()
    originals = bridge.prepare(root)
    candidate = procession.build(root)
    ids = {k: bridge.index(v) for k, v in candidate.items()}
    saved = bridge.validate(json.loads((reference / "result.json").read_bytes()))
    runner = script(originals["camp"], dst)
    groups = family()
    require(
        len(groups) == 12 and len(saved) == sum(map(len, groups.values())) == 108, "missing parties"
    )
    records = []
    schedule = (
        ("audit", "group", False),
        ("audit", "group", True),
        ("time", "alone", False),
        ("time", "group", False),
        ("time", "group", True),
        ("time", "alone", True),
    )
    for audit, mode, back in schedule:
        jobs = []
        for i, ((k, *_), questions) in enumerate(groups.items()):
            qs = list(reversed(questions)) if back else questions
            jobs.append(
                Job(
                    str(i),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(runner),
                        encode(qs).decode(),
                        str(candidate[k]),
                        encode(ids[k]).decode(),
                        audit,
                        mode,
                    ],
                    timeout=195,
                )
            )
        start = time.perf_counter()
        results = run_jobs(jobs, 12)
        wall = time.perf_counter() - start
        items = []
        for i, ((label, qs), result) in enumerate(zip(groups.items(), results, strict=True)):
            require(
                result.key == str(i)
                and not result.error
                and not result.timed_out
                and not result.stdout_truncated
                and result.exitcode == 0,
                (i, result.stderr.decode(errors="replace")[:670]),
            )
            seen = {}
            receipts = []
            for q, (actual, proof, owner, hit) in zip(
                reversed(qs) if back else qs,
                map(json.loads, result.stdout.splitlines()),
                strict=True,
            ):
                true, old = saved[label[0], digest(q)]
                require(
                    actual == true and proof == (old if audit == "audit" else None),
                    ("wrong shared result", label, q, old, proof),
                )
                key = actual["paid"]
                if mode == "alone":
                    require(hit == 0 and owner == q["seed"], "direct group did not run")
                else:
                    require(
                        int(key in seen) == hit and seen.setdefault(key, q["seed"]) == owner,
                        "unexpected price reuse",
                    )
                receipts.append([digest(q), digest(actual), owner, hit])
            items.append([label, round(result.elapsed, 6), receipts])
        records.append(
            {"audit": audit, "mode": mode, "reverse": back, "wall": round(wall, 6), "groups": items}
        )
        print(
            audit,
            mode,
            back,
            round(wall, 4),
            sum(sum(x[-1] for x in v[2]) for v in items),
            flush=True,
        )
        (dst / "timing.json").write_bytes(
            encode(
                {"rankEligible": False, "source": ids, "script": checksum(runner), "runs": records}
            )
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
