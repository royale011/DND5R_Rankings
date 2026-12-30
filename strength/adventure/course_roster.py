"""Each registered opening gets a real lifetime, ordinary control and four declared policies."""

import argparse
import json
from pathlib import Path

from . import course_party as actors
from . import course_trials as early
from . import stone_days as runner
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

BATCHES = (6842101, 7093813)
SEEDS = tuple(n + i for n in BATCHES for i in range(2))
POLICIES = ("active", "private", "keep-door", "no-rest")


def schedule(picks):
    jobs = []
    for n in SEEDS:
        for q in early.cases(n):
            if q["label"] not in POLICIES:
                continue
            for k in picks:
                jobs.append(dict(q, world=dict(q["world"], subject=k)))
    return jobs


def batch(work, folder, pack, workers):
    jobs = schedule(pack["candidates"])
    h = pack["edition"]
    native = pack["native"]
    d = folder / h
    verify_bundle(d, h)
    verify_bundle(folder / native, native)
    target = work / (h + ".jsonl")
    if target.exists():
        pairs = list(map(json.loads, target.read_bytes().splitlines()))
    else:
        pairs = runner.jobs(
            [*runner.NODE, str(d / "verify.mjs"), str(d)], jobs, workers, 3
        )
    require(
        len(pairs) == len(jobs)
        and all(
            (r["seed"], r["label"], r["route"]["assignment"]["subject"])
            == (q["world"]["seed"], q["label"], q["world"]["subject"])
            for q, r in zip(jobs, pairs, strict=True)
        ),
        "different pilot",
    )
    verify_bundle(d, h)
    verify_bundle(folder / native, native)
    if not target.exists():
        write(target, runner.lines(pairs))
    return dict(pack, plan=digest(jobs), records=digest(pairs))


def run(day, cards, work, workers, existing=None):
    require(
        not work.is_relative_to(ROOT) and not (work / "roster.json").exists(),
        "new external work directory",
    )
    work.mkdir(exist_ok=True, parents=True)
    rows, unbound = actors.selection(cards)
    group = existing or actors.party.build(work, list(rows), subclass_registry=True)
    require(group.name == actors.PACK, "different source transaction edition")
    packs, choices = actors.create(work, day, group, rows)
    results = []
    for i, pack in enumerate(packs):
        print(i + 1, pack["edition"], len(pack["candidates"]), flush=True)
        results.append(batch(work, work, pack, workers))
    write(
        work / "roster.json",
        encode(
            {
                "packs": results,
                "source": group.name,
                "choices": choices,
                "unbound": digest(unbound),
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("day", type=Path)
    p.add_argument("cards", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--existing", type=Path)
    args = p.parse_args()
    run(
        args.day.resolve(),
        args.cards.resolve(),
        args.work.resolve(),
        args.workers,
        args.existing,
    )
