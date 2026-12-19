"""Lossless signed action receipts. Reference and evaluated seats keep separate requests."""

import json

from . import retry_trials as trial
from . import signal_ledger as ledger
from . import tabletop_archive as shape
from .field_profiles import require
from .live_pilot import sha
from .validation import digest, encode, verify_bundle


def batches(heads, tag):
    actual = tag.removeprefix("short-")
    if tag == "relay":
        from .retry_relay import schedule

        program = schedule()
    else:
        program = trial.schedule(actual, short=actual != tag)
    for header, series in zip(heads, program, strict=True):
        *ids, group = series
        require(header[:5] == ids, "changed retry program")
        for i, signatures in zip(
            range(0, len(group), trial.STRIDE), header[5], strict=True
        ):
            jobs = group[i : i + trial.STRIDE]
            require(signatures[0] == digest([j[-1] for _, j in jobs]), "wrong plans")
            yield ids[-1], i, signatures, jobs


def pack(folder, tag):
    heads = json.loads((folder / "complete.json").read_bytes())
    hashes = {}
    blocks = []

    def put(value):
        data = encode(value)
        key = sha(data)
        if key not in hashes:
            hashes[key] = len(blocks)
            blocks.append(data)
        return hashes[key]

    rows = []
    for program, i, expected, jobs in batches(heads, tag):
        if not i:
            verify_bundle(folder / program, program)
        a, b, values = json.loads((folder / f"{program}-{i}.json").read_bytes())
        require(
            [a, b] == expected and len(jobs) == len(values) and digest(values) == b,
            "invalid raw page",
        )
        for x in values:
            mode = tag.removeprefix("short-")
            raw = shape.flat(mode, x)
            bits = ledger.split(raw, put)
            rows.append(
                [
                    bits,
                    put(x["retry"]),
                    put(x["carrierTest"]) if "carrierTest" in x else None,
                ]
            )
    parts = list(ledger.compact(blocks))
    return {
        tag + ".json": encode(
            {"heads": heads, "frames": [sha(x) for x in parts], "rows": rows}
        ),
        **{f"{tag}-{i:03}.json": raw for i, raw in enumerate(parts)},
    }


def restore(files, tag):
    data = json.loads(files[tag + ".json"])
    rows = iter(data["rows"])
    frames = []
    used = set()
    for i, pin in enumerate(data["frames"]):
        part = files[f"{tag}-{i:03}.json"]
        require(sha(part) == pin, "damaged movement ledger")
        frames.extend(ledger.values(part))

    def get(k):
        require(type(k) is int and 0 <= k < len(frames), "invalid segment")
        used.add(k)
        return frames[k]

    for _, _, signatures, jobs in batches(data["heads"], tag):
        results = []
        for _, j in jobs:
            ids, events, room = next(rows)
            x = shape.expand(tag.removeprefix("short-"), ledger.restore(j, ids, get))
            x["retry"] = get(events)
            if room is not None:
                x["carrierTest"] = get(room)
            results.append(x)
        require(digest(results) == signatures[1], "mismatched end of turn")
        for (key, j), r in zip(jobs, results, strict=True):
            yield key, j, r
    require(next(rows, None) is None and len(used) == len(frames), "unused entry")


def triggers(root):
    active = []
    for tag in trial.TAGS:
        path = root / tag
        heads = json.loads((path / "complete.json").read_bytes())
        for program, i, expected, jobs in batches(heads, tag):
            a, b, values = json.loads((path / f"{program}-{i}.json").read_bytes())
            require(
                [a, b] == expected and digest(values) == b, "different short control"
            )
            for (k, _), r in zip(jobs, values, strict=True):
                if trial.requested(r):
                    active.append(k)
    return encode(sorted(active))
