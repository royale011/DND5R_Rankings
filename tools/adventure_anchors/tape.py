"""Measure the bytes actually returned by both the reference and fast programs."""

import gzip
import json
import multiprocessing as mp
import os
import struct
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import shelves
import vault

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import physical_cpus
from strength.storage import ROOT


def init(q):
    os.sched_setaffinity(0, {q.get()})


# Uncompressed length for the selected representation, version, digest
# of the source. Keep a direct alternative for irregular or unique layouts.
HEADER = struct.Struct(">4sBI32s")


def pack(rows):
    data = shelves.flat(rows)
    require(0 < len(data) <= vault.BLOCK and all(x and b"\n" not in x for x in rows), "invalid row")
    raw = vault.codec(data, 9)
    columns = shelves.transform(rows)
    if columns:
        try:
            restored = shelves.undo(columns)
        except (ValueError, OverflowError, RecursionError):
            # Supported JSON, but outside the bounded column reader.
            columns = None
        else:
            require(restored == data, "shape mismatch")
    moved = vault.codec(columns, 9) if columns else None
    use = bool(moved and len(moved) < len(raw))
    chosen = columns if use else data
    payload = moved if use else raw
    require(vault.unpack(raw, len(data)) == data, "direct stream changed")
    if columns:
        require(vault.unpack(moved, len(columns)) == columns, "packed columns changed")
    return HEADER.pack(
        b"5RF1", int(use), len(chosen), bytes.fromhex(vault.sha(data))
    ) + payload, len(raw)


def recover(frame):
    require(HEADER.size < len(frame) <= vault.BLOCK + 1 + HEADER.size, "frame length")
    magic, layout, length, expected = HEADER.unpack_from(frame)
    require(
        magic == b"5RF1" and layout in (0, 1) and 0 < length <= vault.BLOCK, "unrecognized frame"
    )
    payload = vault.unpack(frame[HEADER.size :], length)
    require(len(payload) == length, "short representation")
    raw = shelves.undo(payload) if layout else payload
    require(
        len(raw) <= vault.BLOCK and bytes.fromhex(vault.sha(raw)) == expected,
        "different receiver bytes",
    )
    return raw.split(b"\n")


def bench(job):
    k, part, tag, files = job
    t = time.perf_counter()
    rows = [gzip.decompress((part / x).read_bytes()) for x in files]
    full = shelves.flat(rows)
    proof = vault.sha(full)
    legacy = sum((part / x).stat().st_size for x in files)
    frame, direct = pack(rows)
    require(recover(frame) == rows, "independent round trip")
    use = HEADER.unpack_from(frame)[1]
    # A one-opening sensitivity check. There is NO compression credit
    # for repeated experiments sharing identical earlier history.
    one = 0
    for row in rows:
        data, _ = pack([row])
        require(recover(data) == [row], "independent row")
        one += len(data)
    return [
        k,
        tag,
        len(rows),
        len(full),
        legacy,
        direct,
        len(frame),
        proof,
        use,
        round(time.perf_counter() - t, 5),
        one,
    ]


def groups(part):
    doc = json.loads((part / "receipt.json").read_bytes())
    start = 0
    size = 0
    cur = []
    for i, (_, _, _, rows) in enumerate(doc["jobs"]):
        for n in range(len(rows)):
            name = f"row-{i}-{n}.json.gz"
            data = (part / name).read_bytes()
            length = int.from_bytes(data[-4:], "little")
            require(0 < length <= vault.BLOCK, "too large")
            if cur and length + 1 + size > vault.BLOCK:
                yield (doc["day"], part, start, cur)
                start += len(cur)
                cur = []
                size = 0
            size += int(bool(cur)) + length
            cur.append(name)
    if cur:
        yield (doc["day"], part, start, cur)


def run(root, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "outside")
    out.mkdir()
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    cpus = physical_cpus()
    require(len(cpus) == 16, "same physical cores")
    for c in cpus:
        q.put(c)
    table = []
    # Do not mix paired results into a single compressed block.
    with ProcessPoolExecutor(16, mp_context=ctx, initializer=init, initargs=(q,)) as pool:
        for k in ("2A", "2E", "4A"):
            for mode in ("direct", "fast"):
                tests = list(groups(root / k / mode))
                start = time.perf_counter()
                records = list(pool.map(bench, tests))
                wall = time.perf_counter() - start
                totals = [sum(row[i] for row in records) for i in (2, 3, 4, 5, 6, 10)]
                table.append(
                    {
                        "name": k,
                        "mode": mode,
                        "wall": round(wall, 6),
                        "frames": records,
                        "sizes": totals,
                        "rankEligible": False,
                    }
                )
                print(k, mode, len(records), totals, round(wall, 3), flush=True)
                (out / "tape.json").write_bytes(encode(table))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
