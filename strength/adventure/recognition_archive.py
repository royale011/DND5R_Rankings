"""Signed batches from the chapter seven replay; can be checked without Node."""

import json

from . import recognition_hands as hands
from . import recognition_trials as trial
from . import signal_ledger as ledger
from . import tabletop_archive as sessions
from .field_profiles import require
from .live_pilot import sha
from .validation import digest, encode, verify_bundle


def schedule(tag):
    if tag == "trial":
        yield from trial.schedule()
    else:
        require(tag in ("hands", "damage"), "unknown trial")
        yield from hands.schedule(damage=tag == "damage")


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
    for (kind, m, native, uid, engine, batch), part in zip(
        schedule(tag), heads, strict=True
    ):
        verify_bundle(p / engine, engine)
        require(part[:5] == [kind, m, native, uid, engine], "program mismatch")
        for i, sig in zip(range(0, len(batch), 32), part[5], strict=True):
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
                item = ledger.split(sessions.flat(kind, x), pool)
                rows.append(
                    [item, pool(x["carrierTest"])]
                    if tag in ("hands", "damage")
                    else item
                )
    parts = list(ledger.compact(blocks))
    return {
        tag + ".json": encode(
            {"heads": heads, "frames": [sha(b) for b in parts], "records": rows}
        ),
        **{f"{tag}-{k:03}.json": b for k, b in enumerate(parts)},
    }


def restore(files, tag):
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

    for (kind, m, native, uid, engine, batch), part in zip(
        schedule(tag), data["heads"], strict=True
    ):
        require(part[:5] == [kind, m, native, uid, engine], "program mismatch")
        for i, (a, b) in zip(range(0, len(batch), 32), part[5], strict=True):
            jobs = batch[i : i + 32]
            require(a == digest([j[-1] for _, j in jobs]), "substituted request")
            rs = []
            for _, j in jobs:
                row = next(records)
                if tag in ("hands", "damage"):
                    rec = ledger.restore(j, row[0], get)
                    rec["carrierTest"] = get(row[1])
                else:
                    rec = sessions.expand(kind, ledger.restore(j, row, get))
                rs.append(rec)
            require(b == digest(rs), "substituted answer")
            for (k, j), r in zip(jobs, rs, strict=True):
                yield k, j, r
    require(
        next(records, None) is None and len(used) == len(blocks), "unreferenced rows"
    )
