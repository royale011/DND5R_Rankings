"""Measure fresh, local-only and warm caches on the very same starts."""

import json
import sys
import time
from collections import Counter
from pathlib import Path

import batch
import bench
import challenge

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import run_jobs


def select(day, kind):
    x = bench.tasks(day)
    if kind == "small":
        n = 2 if day == "2A" else 1
        x = [(g, h) for g, h in x if h[1] < n and (day != "2A" or g[0] % 3 == 0)]
    if kind in ("mixed", "small"):
        return sorted(x, key=lambda q: (q[1][1] // 2, q[0][0], q[1]))
    return x


def run(f, src, out, day, subject, kind, method, reverse=False):
    require(
        kind in ("fixed", "mixed", "small", "long")
        and method in ("check", "ref", "local", "table", "fast", "wave", "profile"),
        "bad request",
    )
    started = time.perf_counter()
    batch.check(out)
    out.mkdir()
    units = select(day, kind)
    config = {"2A": (8, 4, 24), "3A": (3, 1, 6)}
    size = config[day][{"fixed": 0, "small": 1, "mixed": 2, "long": 2}[kind]]
    options = {
        "SIGHT_WAVE": "yes" if method == "wave" else "no",
        "SIGHT_STATS": "no" if method in ("fast", "ref", "profile") else "yes",
        "SIGHT_LOCAL": "yes" if method == "local" else "no",
        "SIGHT_CHECK": "yes" if method == "check" else "no",
    }
    jobs = bench.makejobs(f, src, out, day, subject, units, size, reverse, options)
    if method == "profile":
        from dataclasses import replace

        jobs = [
            replace(
                job,
                argv=[
                    job.argv[0],
                    "--cpu-prof",
                    "--cpu-prof-interval=750",
                    "--cpu-prof-dir=" + str(out),
                    "--cpu-prof-name=" + day + "-" + str(i) + ".cpuprofile",
                    *job.argv[1:],
                ],
            )
            for i, job in enumerate(jobs)
        ]
    stamp = time.perf_counter()
    results = run_jobs(jobs, 16)
    end = time.perf_counter()
    totals = Counter()
    timer = []
    load = []
    for r in results:
        require(
            not r.error
            and not r.timed_out
            and not r.exitcode
            and not r.stdout_truncated,
            (r.key, r.stderr.decode(errors="replace")[-1040:]),
        )
        load.append(r.elapsed)
        counts = 0
        for line in r.stdout.splitlines():
            if line.startswith(b"sight "):
                totals.update(json.loads(line[6:]))
                counts += 1
            if line.startswith(b"timed "):
                timer.append(json.loads(line[6:]))
        require(
            counts == int(options["SIGHT_STATS"] == "yes"), "missing instrumentation"
        )
    n = sum(len(ids) for ids, h in units)
    require(len(timer) == len(units) and len(list(out.glob("*.gz"))) == n, "short run")
    info = {
        "setup": stamp - started,
        "seconds": end - stamp,
        "timing": timer,
        "jobs": load,
        "stats": dict(totals),
        "count": n,
        "day": day,
        "kind": kind,
        "method": method,
        "reverse": reverse,
        "packs": digest(bench.load(src / "setup.json")),
        "scope": digest(units),
        "rankEligible": False,
    }
    (out / "time.json").write_bytes(encode(info))
    print(
        out.name,
        n,
        round(end - stamp, 3),
        round(sum(load), 2),
        dict(totals),
        flush=True,
    )
    return info


def compare(one, two, day, kind):
    for ids, h in select(day, kind):
        for i in ids:
            challenge.raw_equal([batch.file(root, i, h) for root in (one, two)])


if __name__ == "__main__":
    root, cache = map(Path, sys.argv[1:3])
    src, name, day, role, kind, method = sys.argv[3:9]
    run(
        cache,
        root / src,
        root / name,
        day,
        role,
        kind,
        method,
        sys.argv[9:] == ["reverse"],
    )
    if (root / ("cold-" + day + "-" + role)).exists():
        compare(root / name, root / ("cold-" + day + "-" + role), day, kind)
    print("equal", flush=True)
