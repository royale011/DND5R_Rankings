"""Verify both position orders and the added class-specific movement receipts."""

import json

from . import placement_trials as trial
from . import signal_ledger as ledger
from .field_profiles import require
from .live_pilot import sha
from .validation import digest, encode, verify_bundle


def batches(heads, tag):
    program = trial.schedule
    if tag in ("alarm", "exit", "window"):
        from .placement_exit import schedule as program
    if tag in ("pace", "close"):
        from .placement_pace import schedule as program
    if tag == "witness":
        from .placement_witness import schedule as program
    if tag == "revive":
        from .placement_revival import schedule as program
    if tag in ("ready", "relay"):
        from .placement_relay import schedule as program
    for header, series in zip(heads, program(tag=tag), strict=True):
        *ids, group = series
        require(header[:5] == ids, "different timing program")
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
        rows.extend([ledger.split(x, put), put(x["carrierTest"])] for x in values)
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
            ids, room = next(rows)
            results.append({**ledger.restore(j, ids, get), "carrierTest": get(room)})
        require(digest(results) == signatures[1], "mismatched end of turn")
        for (key, j), r in zip(jobs, results, strict=True):
            yield key, j, r
    require(next(rows, None) is None and len(used) == len(frames), "unused entry")
