"""Turn receipts, shared opening references and benchmarks. No local path in the release."""

import argparse
import json
from pathlib import Path

from . import cavern_bank as bank
from . import cavern_edition as edition
from . import cavern_factor as cross
from . import cavern_quiet as quiet
from . import cavern_trial as trial
from . import signal_ledger as blocks
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

RUNS = {"ordinary": trial, "paired": cross, "muted": quiet, "bank": bank}


def contract(study):
    if study is quiet:
        return quiet.plan()
    return {"version": digest(study.protocol()), "jobs": None}


def pack(folder, name):
    study = RUNS[name]
    plan, heads = json.loads((folder / "complete.json").read_bytes())
    require(
        plan == contract(study) and (folder / "plan.json").read_bytes() == encode(plan),
        "unregistered run",
    )
    pool = []
    ids = {}
    rows = []

    def put(item):
        b = encode(item)
        key = sha(b)
        if key not in ids:
            ids[key] = len(pool)
            pool.append(b)
        return ids[key]

    for (m, src, native, group), head in zip(study.schedule(), heads, strict=True):
        require([m, src, native] == head[:3], "wrong branch")
        engine, stamps = head[3:]
        verify_bundle(folder / engine, engine)
        for i, stamp in zip(range(0, len(group), trial.STRIDE), stamps, strict=True):
            batch = group[i : i + trial.STRIDE]
            a, b, records = json.loads((folder / f"{engine}-{i}.json").read_bytes())
            require(
                stamp == [a, b]
                and a == digest([job[-1] for _, job in batch])
                and b == digest(records),
                "transaction mismatch",
            )
            for (_, job), r in zip(batch, records, strict=True):
                require(r["seed"] == job[-1]["world"]["seed"], "crossed seed")
                rows.append(blocks.split(r, put))
    frames = list(blocks.compact(pool))
    return {
        name + ".json": encode(
            {
                "plan": plan,
                "heads": heads,
                "values": len(pool),
                "frames": [sha(b) for b in frames],
                "records": rows,
            }
        ),
        **{f"{name}-{i:03}.json": b for i, b in enumerate(frames)},
    }


def restore(files, name):
    meta = json.loads(files[name + ".json"])
    study = RUNS[name]
    require(
        meta["plan"] == contract(study),
        "stale policy",
    )
    events = []
    used = set()
    for i, stamp in enumerate(meta["frames"]):
        v = files[f"{name}-{i:03}.json"]
        require(sha(v) == stamp, "frame digest")
        events.extend(blocks.values(v))
    require(len(events) == meta["values"], "missing events")

    def get(i):
        require(type(i) is int and 0 <= i < len(events), "invalid event")
        used.add(i)
        return events[i]

    stream = iter(meta["records"])
    earlier = edition.prior()
    engine = bank if study is bank else edition
    for (m, uid, native, group), head in zip(
        study.schedule(), meta["heads"], strict=True
    ):
        require(
            head[:3] == [m, uid, native]
            and digest(engine.manifest(earlier[uid])) == head[3],
            "unverified engine",
        )
        for i, stamp in zip(range(0, len(group), trial.STRIDE), head[4], strict=True):
            batch = group[i : i + trial.STRIDE]
            require(
                stamp[0] == digest([job[-1] for _, job in batch]), "different request"
            )
            records = []
            for arm, j in batch:
                r = blocks.restore(j, next(stream), get)
                records.append(r)
                yield m, arm, j, r
            require(digest(records) == stamp[1], "changed outcome")
    require(next(stream, None) is None and len(used) == len(events), "orphan records")


def read(root, name):
    return blocks.read(root, name)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("name", choices=list(RUNS))
    q = p.parse_args()
    root = q.root.resolve()
    require(not root.is_relative_to(ROOT), "external output only")
    data = pack(root / q.name, q.name)
    count = sum(1 for _ in restore(data, q.name))
    output = root / (q.name + "-packed")
    output.mkdir()
    for k, v in data.items():
        write(output / k, v)
    print(q.name, count, len(data), sum(len(b) for b in data.values()))
