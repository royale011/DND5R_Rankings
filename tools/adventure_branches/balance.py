"""Balance the remaining 2A work using only compressed sizes of earlier reference runs."""

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import ledger
import matrix
import play
import resolve

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs


def spread(weights, workers):
    require(len(weights) >= workers > 0, "empty lane")
    bins = [[] for _ in range(workers)]
    price = [0] * workers
    for cost, n in sorted(weights, reverse=True):
        require(cost > 0, "missing cost")
        j = min(range(workers), key=lambda i: (price[i], i))
        bins[j].append(n)
        price[j] += cost
    return bins


def make(work, rows, targets, index, waves, reverse):
    # Never mix different maps, resident rules or program addresses in a process.
    groups = defaultdict(list)
    for i in targets:
        cost = max(index[i, m][2] for m in ledger.PAIR)
        groups[rows[i]["unit"]].append((cost, i))
    require(len(groups) == 2, "different street")
    jobs = []
    for q, parts in sorted(groups.items()):
        lots = spread(parts, min(len(parts), waves * 8))
        for group in lots:
            if reverse:
                group.reverse()
            jobs.append((sum(i for i, n in parts if n in group), group))
    jobs.sort(reverse=True)
    return [g for _, g in jobs]


def trial(work, cache, out, waves, reverse):
    ledger.check_space(out)
    start = time.perf_counter()
    out.mkdir(parents=True)
    rows = play.read(work / "catalog.json")
    db = cache / "2A" / "bank"
    index = ledger.load(
        work, "2A", db, play.read(db.parent / "binding.json")["entry"], ledger.key(work, rows, "2A")
    )
    todo, refs = ledger.plan(rows, "2A", "team", index, ledger.PAIR)
    todo = [(i, m, f) for i, m, f in todo if not rows[i]["request"]["control"]]
    stored = {i: source for i, m, f, source, _ in refs if not rows[i]["request"]["control"]}
    n = [r[0] for r in todo]
    batches = make(work, rows, n, index, waves, reverse)
    require(sorted(i for b in batches for i in b) == sorted(n), "lost case")
    jobs = []
    for group in batches:
        calls = [(i, "team", 0, ledger.file(out, i, "team", 0)) for i in group]
        prepared = play.jobs(work, rows, calls)
        args = [
            *prepared[0].argv[:-1],
            encode([v for j in prepared for v in json.loads(j.argv[-1])]).decode(),
        ]
        require(all(j.argv[:-1] == args[:-1] for j in prepared), "multiple programs")
        jobs.append(Job(str(len(jobs)), args, timeout=160, env=prepared[0].env))
    before = time.perf_counter()
    marks = run_jobs(jobs, 16)
    after = time.perf_counter()
    require(
        all(not (r.exitcode or r.error or r.timed_out or r.stdout_truncated) for r in marks),
        [r.stderr.decode()[-380:] for r in marks if r.exitcode],
    )
    rows_out = []
    for i, m, f in matrix.tests(rows, "2A", "team"):
        if rows[i]["request"]["control"]:
            continue
        who = stored.get(i)
        r = (
            resolve.restore(db, index, rows[i], i, m, who, "2A")
            if who
            else play.data(ledger.file(out, i, m, f))
        )
        rows_out.append([i, 0, who or "full", ledger.identify(r), digest(r["journal"])])
    end = time.perf_counter()
    record = {
        "rankEligible": False,
        "waves": waves,
        "reverse": reverse,
        "wall": end - start,
        "running": after - before,
        "tasks": batches,
        "traces": rows_out,
        "workers": [r.elapsed for r in marks],
    }
    # Only now open the independent results.
    # The caller chooses the independent archive only after the run.
    print(waves, reverse, len(jobs), round(after - before, 3), round(end - start, 3), flush=True)
    (out / "result.json").write_bytes(encode(record))
    return record


if __name__ == "__main__":
    work, cache, dest = map(Path, sys.argv[1:4])
    records = [trial(work, cache, dest / str(i), k, i >= 2) for i, k in enumerate((1, 2, 2, 1))]
    source = play.read(work / "client/2A/1/timing.json")["trace"]
    require(all(r["traces"] == source for r in records), "changed route")
    (dest / "report.json").write_bytes(encode(records))
