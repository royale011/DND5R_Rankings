"""Signed batches from the chapter seven replay; can be checked without Node."""

import argparse
import json
from pathlib import Path

from . import harbour_trials as trial
from . import signal_ledger as ledger
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

TAGS = ("watch", "ready", "covered", "corner")


EXTRA = ("courier", "ground", "outside", "bank", "match")


def schedule(tag):
    if tag in EXTRA:
        from . import courier_trials as flight
        from . import courier_walk

        yield from {
            "courier": flight.schedule,
            "ground": courier_walk.schedule,
            "bank": lambda: courier_walk.schedule(True),
            "match": lambda: courier_walk.schedule("match"),
            "outside": flight.outside,
        }[tag]()
        return
    require(tag in TAGS, "wrong batch")
    full = tag if tag in ("covered", "corner") else tag == "ready"
    for (m, native, uid, engine), (mode, batch) in zip(
        trial.engines(full), trial.schedule(full), strict=True
    ):
        require(mode == m, "wrong grid")
        yield m, native, uid, engine, batch


def pack(p, tag):
    heads = json.loads((p / "complete.json").read_bytes())
    index = {}
    blocks = []

    def pool(x):
        b = encode(x)
        k = sha(b)
        if k not in index:
            index[k] = len(blocks)
            blocks.append(b)
        return index[k]

    rows = []
    for (m, _, uid, engine, batch), part in zip(schedule(tag), heads, strict=True):
        verify_bundle(p / engine, engine)
        require(part[:3] == [m, uid, engine], "program mismatch")
        for i, sig in zip(range(0, len(batch), 32), part[3], strict=True):
            a, b, rs = json.loads((p / f"{engine}-{i}.json").read_bytes())
            jobs = batch[i : i + 32]
            require(
                a == digest([j[-1] for _, j in jobs])
                and b == digest(rs)
                and sig == [a, b]
                and len(rs) == len(jobs),
                "changed replay",
            )
            for x in rs:
                item = ledger.split(x, pool)
                rows.append([item, pool(x["carrierTest"])] if tag in EXTRA else item)
    parts = list(ledger.compact(blocks))
    return {
        tag + ".json": encode(
            {"heads": heads, "frames": [sha(b) for b in parts], "records": rows}
        ),
        **{f"{tag}-{k:03}.json": b for k, b in enumerate(parts)},
    }


def restore(files, tag):
    require(tag in TAGS + EXTRA, "unexpected panel")
    data = json.loads(files[tag + ".json"])
    records = iter(data["records"])
    blocks = []
    used = set()
    for k, pin in enumerate(data["frames"]):
        raw = files[f"{tag}-{k:03}.json"]
        require(sha(raw) == pin, "changed frame")
        blocks.extend(ledger.values(raw))

    def get(i):
        require(type(i) is int and 0 <= i < len(blocks), "invalid index")
        used.add(i)
        return blocks[i]

    for (m, _, uid, engine, batch), part in zip(
        schedule(tag), data["heads"], strict=True
    ):
        require(part[:3] == [m, uid, engine], "program mismatch")
        for i, (a, b) in zip(range(0, len(batch), 32), part[3], strict=True):
            jobs = batch[i : i + 32]
            require(a == digest([j[-1] for _, j in jobs]), "substituted request")
            rs = []
            for _, j in jobs:
                row = next(records)
                if tag in EXTRA:
                    rec = ledger.restore(j, row[0], get)
                    rec["carrierTest"] = get(row[1])
                else:
                    rec = ledger.restore(j, row, get)
                rs.append(rec)
            require(b == digest(rs), "substituted answer")
            for (k, j), r in zip(jobs, rs, strict=True):
                yield k, j, r
    require(
        next(records, None) is None and len(used) == len(blocks), "unreferenced rows"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("tag", choices=TAGS + EXTRA)
    a = p.parse_args()
    root = a.root.resolve()
    require(not root.is_relative_to(ROOT), "external only")
    data = pack(root / a.tag, a.tag)
    target = root / (a.tag + "-packed")
    target.mkdir()
    for k, v in data.items():
        write(target / k, v)
    print(a.tag, len(data), sum(len(v) for v in data.values()))
