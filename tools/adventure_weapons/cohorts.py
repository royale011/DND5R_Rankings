"""Shared, validated fixtures for the two level-13 weapon users."""

import json
import lzma
import multiprocessing as mp
import os
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

from strength.adventure import longsword_control as dex
from strength.adventure import longsword_station
from strength.adventure import spear_trials as strength
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import physical_cpus
from strength.storage import ROOT, checksum

TAPES = {
    "ability-review-20261226/weapons.jsonl.xz": "af4b8a3df44e69362f19e697cbf3fe2d5974454d16c59948c9ca00363316bd3a",
    "ability-review-20261226/weapon-station.jsonl.xz": "553acc3640a5aaada79d8a4839f949dfeaf4197d2251044c156a8e8346a29176",
    "spear-pair-20261226/trial.jsonl.xz": "5c95c55c7cc55f8f309b614bc5de2c4f0156d710ddb8a11dbbcf8d3a2cd507cd",
}
PARTS = (
    "arms/sums.json",
    "body/bodies.json",
    "casts/spells.json",
    "controls/controls.json",
    "hands/openings.json",
    "health/sums.json",
    "party/profiles.json",
    "prices/extra.json",
    "stock/stock.json",
    "hands/cards/damage-build-cards.sqlite3",
)
SOURCE = "d498cc06c9f8fe6569ca05abc9aa4915daf2e8248fc66a9aa1124e94479fbc3d"
RULES = "9f49b75eb87dcefc330981470fc9bb58cc54b63f05f9ce88ada439c5ec662961"
DATA = None
JOBS = range(572)


def protect(path):
    p = path.resolve()
    require(
        p.is_relative_to(Path("/tmp")) and not p.is_relative_to(ROOT.resolve()),
        "external scratch required",
    )
    require(
        shutil.disk_usage(Path.home()).free >= 317 * (1 << 30)
        and shutil.disk_usage("/tmp").free >= 8 * (1 << 30),
        "reserve space",
    )


def steel_cost():
    from strength.adventure.chain_catalog import read

    large = read("items-base.json", "/baseitem/75")
    old = read("items-base.json", "/baseitem/118")
    require(
        large["source"] == old["source"] == "XPHB"
        and large["name"] == "Greatsword"
        and large["dmg1"] == "2d6"
        and large["mastery"] == ["Graze|XPHB"]
        and old["name"] == "Longsword",
        "gear drift",
    )
    return large["value"] - old["value"], (large["weight"] - old["weight"]) * 100


def inputs(src):
    return digest({k: checksum(src / k) for k in PARTS})


def decks(src):
    global DATA
    from rules import stamps

    protect(src)
    require(digest(stamps()) == RULES, "different weapon rules")
    require(inputs(src) == SOURCE, "other roster")
    DATA = dex.trial.bridge.setup(src)
    table = dex.pilot.draws()
    require(
        len(table) == 572
        and len({s for s, *_ in table}) == 572
        and strength.repeat.N == 8,
        "unreviewed workload",
    )
    for rows in (table[:286], table[286:]):
        require(
            len({tuple(sorted(names)) for _, _, names in rows}) == 286, "trio drift"
        )
    return DATA


def references():
    out = []
    for name, stamp in TAPES.items():
        path = ROOT / "docs/work-notes" / name
        require(checksum(path) == stamp, "different archive")
        with lzma.open(path) as body:
            rows = [json.loads(line) for line in body]
        require(len(rows) == 572, "missing archive rows")
        out.append(rows)
    return list(zip(*out, strict=True))


def pin(q):
    cpu = q.get()
    os.sched_setaffinity(0, {cpu})
    require(os.sched_getaffinity(0) == {cpu}, "worker affinity")


@contextmanager
def pool():
    context = mp.get_context("fork")
    cpus = physical_cpus()
    require(len(cpus) == 16 and len(set(cpus)) == 16, "physical worker plan")
    pending = context.Queue()
    for cpu in cpus:
        pending.put(cpu)
    with context.Pool(len(cpus), initializer=pin, initargs=(pending,)) as workers:
        yield workers


def measure(workers, fn, orders, label):
    t = time.perf_counter()
    results = []
    for answer in workers.imap_unordered(fn, orders, chunksize=1):
        results.append(answer)
        if len(results) % 143 == 0:
            print(label, len(results), round(time.perf_counter() - t, 2), flush=True)
    wall = time.perf_counter() - t
    return sorted(results), wall


def original(j):
    c = dex.pilot.draws()[j]
    x = dex.play(DATA, j)
    y = longsword_station.play(DATA, c, json.loads(encode(x)))
    z = strength.play(DATA, j)
    return [j, digest([x, y, z])]


def check_original(src, output):
    protect(output)
    require(not output.exists(), "new results only")
    decks(src)
    with pool() as w:
        rows, seconds = measure(w, original, JOBS, "fixed")
    want = [[i, digest(list(v))] for i, v in enumerate(references())]
    for a, b in zip(rows, want, strict=True):
        require(a == b, ("unreproducible input", a, b))
    output.write_bytes(
        encode({"rows": rows, "seconds": seconds, "rankEligible": False})
    )
    print("fixed", len(rows), seconds, flush=True)


if __name__ == "__main__":
    import sys

    check_original(*map(Path, sys.argv[1:]))
