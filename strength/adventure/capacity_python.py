"""Time two already-published cohorts on Linux, rejecting drift in either grid."""

import json
import lzma
import os
import sys
import time
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

from strength.adventure import pangil_clash as clash
from strength.adventure import volunteer_rescue as patrol
from strength.adventure import volunteer_rescue_check as archive
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from strength.storage import ROOT


def clearing(row):
    first = int(row["batch"]) * 512
    counts = Counter()
    for seed in clash.base.SEEDS[first : first + 512]:
        counts.update(
            clash.simulate(
                row["mode"], seed, row["replaced"], clash.SCENES[row["plan"]]
            )
        )
    require(
        counts["n"] == 512
        and all(
            int(v) == counts[k]
            for k, v in row.items()
            if k not in ("mode", "replaced", "plan", "batch", "rankEligible")
        )
        and set(counts) <= set(row),
        "changed combat",
    )
    return 512, [
        row["mode"],
        row["plan"],
        row["replaced"],
        row["batch"],
        digest(dict(counts)),
    ]


def lane(pair):
    cpu, rows = pair
    os.sched_setaffinity(0, {cpu})
    require(os.sched_getaffinity(0) == {cpu}, "physical core")
    samples = []
    n = 0
    t = time.perf_counter()
    for row in rows:
        count, sample = exercise(row)
        samples.append(sample)
        n += count
    return {
        "cpu": cpu,
        "count": n,
        "seconds": round(time.perf_counter() - t, 6),
        "result": digest(samples),
    }


def run(topic, table, job):
    # Fork only after loading the signed input once. No worker writes it back.
    global exercise
    exercise = job
    cores = physical_cpus()
    require(1 <= len(cores) <= 16, "restrict to physical cores")
    with get_context("fork").Pool(len(cores)) as pool:
        t = time.perf_counter()
        jobs = [(c, table[i :: len(cores)]) for i, c in enumerate(cores)]
        items = pool.map(lane, jobs, chunksize=1)
        return {
            "topic": topic,
            "seconds": round(time.perf_counter() - t, 6),
            "cores": len(cores),
            "items": items,
        }


def pangil():
    clash.build()
    table = [r for r in clash.data(clash.PUBLIC / "contact.csv") if r["batch"] != "2"]
    require(len(table) == 416, "missing cohorts")
    clash.stats()
    clash.simulate("square", clash.base.SEEDS[0], "none", clash.SCENES["here"])
    return run("pangil", table, clearing)


def rescue(src):
    archive.verify()
    table = patrol.model.fresh()
    with lzma.open(archive.PUBLIC / archive.TAPE) as tape:
        expected = {
            seed: encode([seed, actual]) for seed, actual, _, _ in map(json.loads, tape)
        }
    require(
        len(table) == len(expected) == 572 and {x[0] for x in table} == expected.keys(),
        "missing starts",
    )
    deck, _, config = patrol.led.prepare(src)
    bundle = patrol.led.bundles(deck)

    def act(c):
        result = patrol.play(c, config, bundle, "respond")
        require(
            len(result[1]) == 82 and encode(result) == expected[c[0]],
            "changed patrol " + str(c[0]),
        )
        return len(result[1]), [c[0], digest(result)]

    return run("pyarados", table, act)


def cached():
    from statistics import median

    from strength import build_careers, range_check
    from strength.benchmark import fingerprint
    from strength.scoring import Scores

    root = ROOT / "data/strength"
    release = json.loads((root / "current.json").read_bytes())
    folder = root / "local" / release["release"]
    labels = {q["书目版本身份"] for q in clash.data(range_check.BASELINE)}
    tick = time.perf_counter
    start = tick()
    banks = (Scores(folder, include_keys=labels), build_careers.load(folder)[0])
    load = tick() - start
    seconds = []
    signatures = set()
    for _ in range(20):
        first = tick()
        answers = [bank.evaluate() for bank in banks]
        seconds.append(tick() - first)
        signatures.add(tuple(fingerprint(t) for t in answers))
    require(
        len(signatures) == 1 and [len(t) for t in answers] == [2308, 40],
        "different public projection",
    )
    return {
        "topic": "cached",
        "source": release,
        "rankEligible": False,
        "seconds": seconds,
        "load": load,
        "median": median(seconds),
        "subjects": [len(t.subjects) for t in banks],
        "stages": [len(t) for t in answers],
        "rows": [len(t.base_points) for t in banks],
        "evidence": next(iter(signatures)),
    }


if __name__ == "__main__":
    target = Path(sys.argv[1])
    require(
        not target.resolve().is_relative_to(ROOT.resolve()) and not target.exists(),
        "external result only",
    )
    if sys.argv[2:] == ["--cached"]:
        result = cached()
        print(
            result["topic"],
            result["median"],
            result["load"],
            result["subjects"],
            result["stages"],
            result["rows"],
        )
    else:
        result = rescue(Path(sys.argv[2])) if len(sys.argv) > 2 else pangil()
        print(
            result["topic"], result["seconds"], sum(t["count"] for t in result["items"])
        )
    target.write_bytes(encode(result))
