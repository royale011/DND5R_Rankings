"""Reference runs; a group is only a way of amortizing one process startup."""

import gzip
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import bridge
import drivers
from assemble import MODES

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum


def read(p):
    return json.loads(p.read_bytes())


def data(p):
    return json.loads(gzip.decompress(p.read_bytes()))


def lane(r):
    k = r["day"]
    return ("s1" if r["request"]["control"] else "s5") if k == "2A" else k


def jobs(work, rows, batch, slow=False, small=False):
    d = defaultdict(list)
    for key, mode, die, path in batch:
        r = rows[key]
        prog = work / r["unit"]
        script = (
            work / "observers" / ("turn.mjs" if slow and r["day"] == "3A" else lane(r) + ".mjs")
        )
        d[script, prog, r["day"]].append(
            {"file": str(path), "mode": mode, "die": die, "q": r["request"]}
        )
    calls = []
    for (script, prog, k), args in d.items():
        require(prog.resolve().is_relative_to(work.resolve()), "bad program")
        verify_bundle(prog, prog.name)
        size = 1 if small else {"2A": 3, "4C": 2}.get(k, 1)
        for j in range(0, len(args), size):
            q = encode(args[j : j + size]).decode()
            cmd = (
                [str(prog), q] if k != "4C" else [q, str(prog), encode(bridge.index(prog)).decode()]
            )
            if k == "2A":
                cmd.insert(1, "2A")
            calls.append(
                Job(
                    str(len(calls)),
                    ["node", "--v8-pool-size=1", str(script), *cmd],
                    timeout=320,
                    env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                )
            )
    return calls


def read_phase(work, rows, out, batch, results):
    measures = []
    for i, m, f, p in batch:
        q = rows[i]
        r = data(p)
        require(
            r["q"] == q["request"]
            and r["journal"]["mode"] == m
            and r["journal"]["key"]
            == q["request"].get("seed", q["request"].get("q", {}).get("seed")),
            "moved branch",
        )
        if m == "parent" and q["prior"] and q["day"] != "3A":
            require(digest(r["record"]) == q["prior"], (i, digest(r["record"]), q["prior"]))
        measures.append([i, m, f, checksum(p)])
    manifest = {"records": measures, "timings": results, "rankEligible": False}
    (out / "index.json").write_bytes(encode(manifest))


def exercise(work, out, items, slow=False, workers=16):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "fresh outside")
    out.mkdir(parents=True)
    rows = read(work / "catalog.json")
    batch = [(i, m, f, out / (str(i) + "-" + m + "-" + str(f) + ".gz")) for i, m, f in items]
    calls = jobs(work, rows, batch, slow)
    start = time.perf_counter()
    outcomes = run_jobs(calls, workers) if calls else []
    wall = time.perf_counter() - start
    failures = [
        (r.key, r.stderr.decode(errors="replace")[:1380])
        for r in outcomes
        if r.exitcode or r.error or r.timed_out or r.stdout_truncated
    ]
    print(out.name, len(batch), len(calls), round(wall, 4), len(failures), flush=True)
    if failures:
        print(failures[:3], flush=True)
    require(not failures, "unresolved executions")
    read_phase(
        work,
        rows,
        out,
        batch,
        {"workers": workers, "wall": wall, "jobs": [r.elapsed for r in outcomes]},
    )


def pilot(work, dest):
    drivers.materialize(work)
    rows = read(work / "catalog.json")
    queue = []
    for code in ("2A", "2E", "doors", "3A", "4C"):
        indices = [i for i, x in enumerate(rows) if x["day"] == code]
        for j in (0, len(indices) // 2):
            for m in MODES:
                queue.append((indices[j], m, 10 if code == "4C" else 0))
    exercise(work, dest, queue)


if __name__ == "__main__":
    pilot(*map(Path, sys.argv[1:3]))
