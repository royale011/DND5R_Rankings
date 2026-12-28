import sys
from dataclasses import replace
from pathlib import Path

import batch
import exercise as e
import play

from strength.physical_workers import run_jobs

cache, src, dest = map(Path, sys.argv[1:4])
batch.check(dest)
dest.mkdir()
raw = play.read(cache / "catalog.json")
code = play.read(src / "setup.json")
jobs = []
for start in [96, 120, 144, 168, 500, 508, 556, 564]:
    day = raw[start]["day"]
    unit = raw[start]["unit"]
    count = 4 if day == "2A" else 6

    def opt(i, n, day=day, unit=unit):
        return e.config(
            raw[i],
            i,
            (0, n, 0, 0),
            "team" if day == "3A" else "brief",
            dest / f"{i}-{n}.gz",
            src / code["units"][unit],
        )

    packet = (
        [opt(i, n) for i in range(start, start + 2) for n in range(count)]
        if day == "2A"
        else [[opt(start, n), opt(start + 1, n)] for n in range(count)]
    )
    q = e.task(src, day, unit, packet, start)
    args = [
        q.argv[0],
        "--cpu-prof",
        "--cpu-prof-interval=300",
        "--cpu-prof-dir=" + str(dest),
        "--cpu-prof-name=" + day + str(start) + ".cpuprofile",
        *q.argv[1:],
    ]
    jobs.append(replace(q, argv=args))
for r in run_jobs(jobs, 8):
    print(r.key, r.exitcode, round(r.elapsed, 2), r.stderr.decode()[:490])
    if r.exitcode or r.timed_out or r.error:
        raise RuntimeError("failed observation")
