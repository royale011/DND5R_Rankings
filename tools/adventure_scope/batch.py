"""Independent or grouped local replays. Never alter a signed roster or its weather."""

import shutil
import sys
import time
from collections import defaultdict
from itertools import batched, product
from pathlib import Path

import exercise as e

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import physical_cpus, run_jobs
from strength.storage import checksum


def check(folder):
    e.cases.restrict(folder)
    require(
        len(physical_cpus()) == 16 and shutil.disk_usage("/tmp").free > 12 << 30,
        "space/CPU",
    )


def cases(day):
    if day == "2A":
        return [(i,) for i in range(192)]
    require(day == "3A", "scope")
    return [(i, i + 1) for i in (*range(500, 516, 2), *range(556, 572, 2))]


def hands(day, i):
    size = 6 if day == "3A" else 4
    return [
        (*c, 0) for c in product(range(size), range(1 if i < 96 else size), range(size))
    ]


def key(i, card):
    return str(i) + "-" + "".join(map(str, card))


def file(root, i, card):
    return root / (key(i, card) + ".gz")


def execute(f, r, root, day, policy, units, per, reverse=False):
    check(root)
    root.mkdir(exist_ok=True)
    rows, _ = e.library.validate(f, day, e.branch.CACHE)
    code = e.play.read(r / "setup.json")
    for unit in sorted({rows[i[0]]["unit"] for i, c in units}):
        bundle = code["units"][unit]
        verify_bundle(r / bundle, bundle)
    require(len(set(units)) == len(units), "repeated rows")
    packed = defaultdict(list)
    for ids, hand in units:
        q = [
            e.config(
                rows[i],
                i,
                hand,
                policy,
                file(root, i, hand),
                r / code["units"][rows[i]["unit"]],
            )
            for i in ids
        ]
        packed[rows[ids[0]]["unit"]].append(q if day == "3A" else q[0])
    scripts = {k: checksum(r / (k + ".mjs")) for k in code["driver"]}
    jobs = []
    for unit, values in packed.items():
        for item in batched(values, per):
            jobs.append(e.task(r, day, unit, item, len(jobs)))
    total = 0
    if reverse:
        jobs.reverse()
    started = time.perf_counter()
    declared = digest([code, scripts, units, day, policy, per, reverse])
    path = root / "timing.json"
    resume = (
        e.play.read(path)
        if path.is_file()
        else {
            "id": declared,
            "groups": [],
            "day": day,
            "policy": policy,
            "rankEligible": False,
        }
    )
    require(resume["id"] == declared, "different batch")
    for n, group in enumerate(batched(jobs, 128)):
        check(root)
        if n < len(resume["groups"]):
            continue
        start = time.perf_counter()
        res = run_jobs(group, 16)
        took = time.perf_counter() - start
        for t in res:
            require(
                not t.error
                and not t.timed_out
                and not t.exitcode
                and not t.stdout_truncated,
                (t.key, t.stderr.decode(errors="replace")[-890:]),
            )
        total += len(res)
        resume["groups"].append([took, [x.elapsed for x in res]])
        path.write_bytes(encode(resume))
        print(
            day,
            policy,
            n,
            len(res),
            total,
            len(jobs),
            round(took, 2),
            round(time.perf_counter() - started, 1),
            flush=True,
        )
    count = sum(len(x) for x, c in units)
    require(len(list(root.glob("*.gz"))) == count, "missing rows")
    return resume


def all_cases(day):
    return [(ids, c) for ids in cases(day) for c in hands(day, ids[0])]


if __name__ == "__main__":
    f, r, root = map(Path, sys.argv[1:4])
    day, policy = sys.argv[4:6]
    execute(f, r, root, day, policy, all_cases(day), int(sys.argv[6]))
    print("complete")
