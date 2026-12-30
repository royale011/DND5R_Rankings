"""Preselect the 65 sign reversals for inspection. Reuse no outcome from another subclass."""

import json
import sys
from functools import lru_cache
from pathlib import Path

from strength.adventure import growth_report as review
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

source = review.base
pair = review.pair


@lru_cache(None)
def shortlist():
    path = review.PUBLIC / "comparison.csv.gz"
    report = json.loads((review.PUBLIC / "evidence.json").read_bytes())
    require(
        next(x[2] for x in report["files"] if x[0] == path.name)
        == sha(path.read_bytes()),
        "different review",
    )
    names = {
        x["identity"]
        for x in data(path)
        if x["batch"] == "all" and int(x["oldNet"]) * int(x["pairedNet"]) < 0
    }
    require(len(names) == 65, "different reversals")
    return frozenset(names)


def schedule(deck):
    tasks = [
        (i, h)
        for i, (k, entries) in enumerate(deck)
        if k[0] in shortlist()
        for h in range(len(entries))
    ]
    require(len(tasks) == 620, "new choices")
    return tasks


def groups(deck):
    return [i for i, (key, _) in enumerate(deck) if key[0] in shortlist()]


def pin():
    return [
        source.test.signature(),
        sha(Path(__file__).read_bytes()),
        sha((review.PUBLIC / "evidence.json").read_bytes()),
        sha(Path(pair.__file__).read_bytes()),
        sorted(shortlist()),
    ]


def worker(src, folder, n, i):
    stock, cfg = pair.supply.deck(src)
    deck = cfg[0]
    stamp = digest([stock, pair.table(deck)])
    cases = schedule(deck)
    for j in range(i, 572, n):
        seed = pair.probe.draws()[j][0]
        path = folder / f"{seed}.jsonl"
        if path.is_file():
            with path.open("rb") as old:
                require(json.loads(next(old)) == [stamp, j, seed], "changed opening")
                for line, (k, h) in zip(old, cases, strict=True):
                    require(
                        json.loads(line)[0] == [j, k, h, False, "base"],
                        "invalid continuation",
                    )
            continue
        temp = path.with_suffix(".partial")
        with temp.open("wb") as trace:
            trace.write(encode([stamp, j, seed]) + b"\n")
            for k, h in cases:
                result = pair.probe.attempt((j, k, h, False, "base"), cfg)
                trace.write(encode(result) + b"\n")
        temp.replace(path)


def run(src, folder, n):
    require(
        not folder.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    folder.mkdir(exist_ok=True)
    file = folder / "phase.json"
    if not file.exists():
        file.write_bytes(encode(pin()))
    require(file.read_bytes() == encode(pin()), "changed edition")
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(folder), str(n), str(i)],
            timeout=5400,
        )
        for i in range(n)
    ]
    failures = []
    for task in run_jobs(jobs, n):
        if task.exitcode or task.error or task.timed_out:
            failures.append([task.key, str(task.stderr[-670:])])
    require(not failures, str(failures[:2]))
    require(len(list(folder.glob("*.jsonl"))) == 572, "lost rows")


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        worker(src, out, n, int(sys.argv[4]))
