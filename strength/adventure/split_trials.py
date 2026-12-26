"""Field study: never select a play by its future split, health or loot."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import contest_trials as contest
from . import split_edition as edition
from . import stone_days as driver
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

ORIGINAL = contest.eligible(12104001, 128)
FRESH = contest.eligible(15634101, 64)
require(set(ORIGINAL).isdisjoint(FRESH), "reused openings")
MAIN = (
    ("courier", 6),
    ("fetch", 6),
    ("aid", 6),
    ("aid", 18),
    ("fetch", 18),
    ("risk", 6),
)
FOLLOW = (("stay", 6), ("courier", 6), ("fetch", 6), ("aid", 6))


def tasks(substitute, wait):
    roster = [
        q
        for q in contest.cases(contest.WIZARD)
        if q["label"] == "replication"
        and q["world"]["situation"]["strategy"] == "recover"
    ]
    require([q["world"]["seed"] for q in roster] == ORIGINAL, "changed 128 openings")

    def job(base, method, lag, seed=None):
        q = deepcopy(base)
        if seed is not None:
            q["label"] = "fresh"
            q["world"]["seed"] = seed
        if substitute:
            q["world"]["subject"] = contest.REF
        q["world"]["situation"].update(rescue=method, delay=lag)
        return q

    rows = [job(q, m, d) for m, d in (MAIN if wait else MAIN[:1]) for q in roster]
    if wait:
        rows.extend(job(roster[0], m, d, n) for m, d in FOLLOW for n in FRESH)
    return rows


def batches():
    for control in (False, True):
        for wait in (False, True):
            requests = tasks(control, wait)
            for mode in MODES:
                yield mode, control, wait, requests


def run(source, work, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "split.json").exists(),
        "isolated work required",
    )
    out = []
    for mode, control, wait, queries in batches():
        child, base, native = edition.program(source, work, mode, control, wait)
        print(mode, control, wait, len(queries), child.name, flush=True)
        rows = []
        for start in range(0, len(queries), 64):
            batch = queries[start : start + 64]
            piece = work / (child.name + "-" + str(start) + ".json")
            if piece.exists():
                obj = json.loads(piece.read_bytes())
                require(
                    obj["choices"] == digest(batch)
                    and obj["records"] == digest(obj["rows"]),
                    "stale run",
                )
                results = obj["rows"]
            else:
                results = driver.jobs(
                    [*driver.NODE, str(child / "contest_observer.mjs")],
                    batch,
                    workers,
                    3 if control else 1,
                )
                write(
                    piece,
                    encode(
                        {
                            "choices": digest(batch),
                            "records": digest(results),
                            "rows": results,
                        }
                    ),
                )
            rows += results
            print(len(rows), sum(r["vane"] is True for r in rows), flush=True)
        verify_bundle(child, child.name)
        require(
            all(
                (
                    r["mode"],
                    r["label"],
                    r["seed"],
                    r["relief"]["plan"],
                    r["relief"]["delay"],
                )
                == (
                    mode,
                    q["label"],
                    q["world"]["seed"],
                    q["world"]["situation"]["rescue"],
                    q["world"]["situation"]["delay"],
                )
                for r, q in zip(rows, queries, strict=True)
            ),
            "unmatched run",
        )
        write(work / (child.name + ".jsonl"), driver.lines(rows))
        out.append(
            {
                "parent": base,
                "native": native,
                "edition": child.name,
                "files": json.loads((child / "manifest.json").read_bytes()),
                "control": control,
                "wait": wait,
                "mode": mode,
                "choices": digest(queries),
                "records": digest(rows),
            }
        )
    write(work / "split.json", encode({"groups": out, "rankEligible": False}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("parent", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.parent.resolve(), args.work.resolve(), args.workers)
