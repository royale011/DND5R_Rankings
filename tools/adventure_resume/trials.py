"""Only compare after the policies have completed. Keep every scheduled member."""

import json
import sys
import time
from collections import Counter
from pathlib import Path

import ledger
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs

MODES = ("parent", "fixed", "orders", "team")


def one(world, dest, indices, modes=MODES, resume=True, workers=16, extra=None, extension=""):
    ledger.check_space(dest, 1 << 29)
    dest.mkdir(parents=True)
    setup = play.read(world / "setup.json")
    reference = review.load(review.DEST)
    rows, expected = review.index(reference)
    jobs = []
    for k, entry in setup.items():
        verify_bundle(world / "programs" / entry["unit"], entry["unit"])
    for i in indices:
        p = dest / str(i)
        p.mkdir()
        r = rows[i]
        k = r["day"]
        q = {"q": r["request"], "modes": modes, "folder": str(p), "resume": resume}
        if extra:
            q.update(extra)
        args = [
            "node",
            "--v8-pool-size=1",
            str(world / (k + extension + ".mjs")),
            str(world / "programs" / setup[k]["unit"]),
            encode([q]).decode(),
        ]
        jobs.append(
            Job(
                str(i),
                args,
                env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                timeout=240,
            )
        )
    start = time.monotonic()
    results = run_jobs(jobs, workers)
    wall = time.monotonic() - start
    report = []
    bad = []
    for i, r in zip(indices, results, strict=True):
        if r.error or r.timed_out or r.exitcode or r.stdout_truncated:
            bad.append((i, r.exitcode, r.stderr.decode(errors="replace")[-1350:]))
            continue
        item = json.loads(r.stdout)
        signatures = []
        for m in modes:
            before, j, _v, rec = expected[i, m, 0]
            data = play.data(dest / str(i) / (m + ".gz"))
            clock = ledger.identify(data)
            signatures.append([m, clock, digest(data["journal"])])
            if clock != before or data["journal"] != j:
                bad.append(
                    (i, m, clock == before, digest(data["record"]) == rec, data["journal"] == j)
                )
        report.append([i, round(r.elapsed, 6), item, signatures])
    out = {
        "rankEligible": False,
        "workers": workers,
        "wall": wall,
        "modes": modes,
        "resume": resume,
        "items": report,
        "bad": bad,
    }
    (dest / "index.json").write_bytes(encode(out))
    print(
        dest.name,
        len(report),
        len(bad),
        round(wall, 3),
        Counter((b[1], str(b[-1])[:20]) for b in bad).most_common(5),
        flush=True,
    )
    if bad:
        print(bad[:2], flush=True)
    require(not bad, "stopped invalid trial")
    return out


if __name__ == "__main__":
    one(Path(sys.argv[1]), Path(sys.argv[2]), [int(x) for x in sys.argv[3:]])
