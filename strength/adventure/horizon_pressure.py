"""Precommitted alternative fire clocks from paid events. No downstream credit."""

from __future__ import annotations

import argparse
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction as F
from pathlib import Path

from . import horizon_trials as t
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, write, sha
from .validation import encode, digest, verify_bundle
from .marginal import contrast

FIRST = (1147051, 1295381)
SIZE = 64
TEAMS = ("outside", "enter", "split", "support")
DRIVER = HERE / "horizon_fire.mjs"
# Only the spell has a native dousing receipt here. Total bucket-load
# thresholds are sensitivity tests, not measurements of a real fire.
CLOCKS = ("fixed", "spell", "two", "three", "six", "minute")
THROWS = {"two": 2, "three": 3, "six": 6}


def cases(seed):
    return [
        dict(seed=seed, team=k, cast=enabled)
        for k in TEAMS
        for enabled in (False, True)
    ]


def score(r, mode, rounds):
    require(mode in CLOCKS and rounds in (2, 3, 4), "unknown hazard")
    cutoff = rounds * 6
    water = r["water"]
    buckets = r["buckets"]
    arrivals = r["arrivals"]
    require(
        len(arrivals) == 3
        and all(n is None or type(n) is int and 0 <= n < 60 for n in arrivals)
        and all(type(n) is int and 0 <= n < 60 for n in buckets)
        and buckets == sorted(buckets)
        and (water is None or type(water) is int and 0 <= water < 6)
        and (water is not None) == r["cast"],
        "unverified history",
    )
    stable = (
        mode == "minute"
        or (mode == "spell" and water is not None and water < cutoff)
        or (
            mode in THROWS
            and (
                (water is not None and water < cutoff)
                or sum(n < cutoff for n in buckets) >= THROWS[mode]
            )
        )
    )
    n = sum(x is not None and x < (60 if stable else cutoff) for x in arrivals)
    # If more time is available, not seeing the last escape before our
    # minute ends does not preclude it. Collapse remains a hard card cutoff.
    return n, 3 if stable else n, stable


def measure(rows, seeds):
    require(
        len(seeds) > 0
        and len(seeds) % 2 == 0
        and len(set(seeds)) == len(seeds)
        and [(r["seed"], r["team"], r["cast"]) for r in rows]
        == [(n, c["team"], c["cast"]) for n in seeds for c in cases(n)],
        "lost paired rescue",
    )
    require(all(r["rankEligible"] is False for r in rows), "invalid fire result")
    results = {}
    for name in TEAMS:
        for rounds in (2, 3, 4):
            for mode in CLOCKS:

                def arm(enabled):
                    batch = [
                        r for r in rows if r["team"] == name and r["cast"] == enabled
                    ]
                    pairs = []
                    counts = Counter()
                    for r in batch:
                        lo, hi, stable = score(r, mode, rounds)
                        pairs.append((r["seed"], F(lo, 3), F(hi, 3)))
                        counts.update(
                            n=1,
                            saved=lo,
                            possible=hi,
                            allThree=int(lo == 3),
                            extended=int(stable),
                            open=int(lo != hi),
                        )
                    return counts, pairs

                before, b = arm(False)
                after, a = arm(True)
                pairs = contrast(b, a)
                parts = [
                    contrast(b[: len(b) // 2], a[: len(a) // 2]),
                    contrast(b[len(b) // 2 :], a[len(a) // 2 :]),
                ]
                results[f"{name}/{rounds}/{mode}"] = dict(
                    held=before,
                    spent=after,
                    change={k: str(v) if type(v) is F else v for k, v in pairs.items()},
                    halves=[(str(p["low"]), str(p["high"])) for p in parts],
                )
    return results


def one(folder, seed):
    return t.days.execute([DRIVER, folder, encode(cases(seed)).decode()])


def run(work, base, workers):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "use a new external directory",
    )
    cpus = physical_set(workers)
    folder = t.edition.build(work, base)
    seeds = [a + i for a in FIRST for i in range(SIZE)]
    plan = dict(
        seeds=seeds,
        example=cases(0),
        edition=folder.name,
        clock=CLOCKS,
        due=[12, 18, 24],
        end=60,
        rankEligible=False,
        program={
            p.name: sha(p.read_bytes())
            for p in (Path(__file__), DRIVER, HERE / "marginal.py")
        },
    )
    write(work / "plan.json", encode(plan))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(cpus,),
    ) as pool:
        tasks = {pool.submit(one, folder, n): n for n in seeds}
        for f in as_completed(tasks):
            write(work / f"runs/{tasks[f]}.json", encode(f.result()))
    verify_bundle(folder, folder.name)
    verify_bundle(work / t.cove.NATIVE, t.cove.NATIVE)
    require(
        all(sha((HERE / k).read_bytes()) == v for k, v in plan["program"].items()),
        "inputs changed",
    )
    rows = [
        r for n in seeds for r in json.loads((work / f"runs/{n}.json").read_bytes())
    ]
    write(work / "pressure.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(
        work / "pressure.json",
        encode(
            dict(plan=plan, observations=digest(rows), results=measure(rows, seeds))
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.work, args.base, args.workers)
