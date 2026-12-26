"""Run the bloodied stop on the existing party and exact intervening state."""

import argparse
import json
from pathlib import Path

from . import retry_cost as cost
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle


def plan(label):
    return [{**q, "mode": "hurt"} for q in cost.plan(label) if q["mode"] == "usual"]


def run(source, out, workers):
    require(not out.is_relative_to(ROOT) and not out.exists(), "fresh external folder")
    out.mkdir(parents=True)
    meta = []
    for tag, uid, _, _ in json.loads((source / "seal.json").read_bytes()):
        folder = source / tag / uid
        verify_bundle(folder, uid)
        jobs = plan(tag)
        rows = cost.stone_days.jobs(
            [*cost.stone_days.NODE, str(HERE / "retry_cost.mjs"), str(folder), tag],
            jobs,
            workers,
            2,
        )
        write(out / (tag + ".jsonl"), b"".join(encode(x) + b"\n" for x in rows))
        meta.append([tag, uid, digest(jobs), digest(rows)])
        print(tag, len(rows), flush=True)
    write(out / "seal.json", encode(meta))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
