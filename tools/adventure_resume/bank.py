"""Bounded on-demand packet cache for the signed two cohorts only.

The manifest pin is provided out-of-band. Never read a Node program from this
archive. Build it again from the separately checked opening and these tools.
"""

import hashlib
import sys
import time
from pathlib import Path

import batch
import branch
import disk
import ledger
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import checksum

HERE = branch.HERE
IDS = {"doors": list(range(244, 500)), "2E": list(range(192, 244))}
ALL = IDS["doors"] + IDS["2E"]
LIMIT = 64 << 20


def readers():
    return {
        p: checksum(HERE / p)
        for p in (
            "bank.py",
            "blocks.mjs",
            "dense.py",
            "buffer.inc",
            "batch.py",
            "branch.py",
            "disk.py",
            "packing.mjs",
            "parcel.mjs",
            "rewind.mjs",
            "load.inc",
            "disk.inc",
            "replay.inc",
        )
    }


def check(index, baseline):
    require(
        index["mode"] == "parent"
        and index["verify"]
        and not index["bad"]
        and not index["rankEligible"],
        "unverified parent",
    )
    require([i for i, t, r in index["items"]] == ALL, "missing, reordered or duplicate entry")
    length = 0
    for i, t, row in index["items"]:
        h, j, *_ = baseline[i, "parent", 0]
        packet = row["packet"]
        require(
            row["mode"] == "parent"
            and row["returned"] == [h, digest(j)]
            and row["at"] == j["tests"][0][1]
            and row["offset"] == 0,
            "late trigger or stale output",
        )
        amount = packet["stored"]
        require(type(amount) is int and 0 < amount <= packet["raw"] <= LIMIT, "invalid packet")
        length += amount
    require(length <= LIMIT, "reassess storage before expanding")
    return length


def validated(raw, packet):
    require(
        len(raw) == packet["stored"] and hashlib.sha256(raw).hexdigest() == packet["address"],
        "frame mismatch",
    )
    return raw


def save(archive, dest):
    ledger.check_space(dest, LIMIT)
    info = play.read(archive / "index.json")
    length = check(info, review.index(review.load(review.DEST))[1])
    dest.mkdir(mode=0o700)
    blob = dest / "frames.bin"
    with blob.open("xb") as body:
        for i, t, item in info["items"]:
            p = archive / str(i) / "frame.z"
            require(
                not p.is_symlink() and p.stat().st_size == item["packet"]["stored"],
                "unsuitable file",
            )
            body.write(validated(p.read_bytes(), item["packet"]))
        require(body.tell() == length, "short pack")
    doc = {
        "v": 1,
        "setup": branch.CACHE,
        "readers": readers(),
        "bytes": length,
        "data": checksum(blob),
        "index": info,
        "rankEligible": False,
    }
    meta = dest / "manifest.json"
    meta.write_bytes(encode(doc))
    print("frames", length, checksum(meta), flush=True)
    return checksum(meta)


def restore(world, bank, pin, dest, day):
    ledger.check_space(dest, LIMIT)
    meta = bank / "manifest.json"
    require(
        not meta.is_symlink() and meta.stat().st_size < 1 << 20 and checksum(meta) == pin,
        "unapproved cache",
    )
    doc = play.read(meta)
    info = doc["index"]
    require(
        day in IDS
        and doc["v"] == 1
        and doc["setup"] == branch.CACHE
        and doc["readers"] == readers()
        and not doc["rankEligible"]
        and info["setup"] == play.read(world / "setup.json"),
        "incompatible runtime",
    )
    length = check(info, review.index(review.load(review.DEST))[1])
    blob = bank / "frames.bin"
    require(
        not blob.is_symlink()
        and blob.stat().st_size == length == doc["bytes"]
        and checksum(blob) == doc["data"],
        "damaged data",
    )
    dest.mkdir(mode=0o700)
    selected = []
    with blob.open("rb") as body:
        for i, t, item in info["items"]:
            size = item["packet"]["stored"]
            if i not in IDS[day]:
                body.seek(size, 1)
                continue
            raw = validated(body.read(size), item["packet"])
            out = dest / str(i)
            out.mkdir()
            (out / "frame.z").write_bytes(raw)
            selected.append([i, t, item])
    (dest / "index.json").write_bytes(encode(info | {"items": selected}))


def client(cache, bank, pin, dest, day, mode):
    require(day in IDS and mode in ("team", "fixed"), "unknown rule or customer")
    ledger.check_space(dest, 1 << 30)
    dest.mkdir(mode=0o700)
    world = dest / "world"
    start = time.perf_counter()
    disk.build(cache, world)
    restore(world, bank, pin, dest / "data", day)
    ready = time.perf_counter()
    batch.run(
        world, dest / "result", IDS[day], mode, dest / "data", width=4 if day == "doors" else 1
    )
    report = {
        "ready": ready - start,
        "total": time.perf_counter() - start,
        "day": day,
        "pin": pin,
        "result": checksum(dest / "result/index.json"),
        "rankEligible": False,
    }
    (dest / "timing.json").write_bytes(encode(report))
    print("including setup and verification", report, flush=True)


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "save":
        save(*map(Path, args))
    else:
        require(cmd == "run", "unknown command")
        cache, location, pin, dest, day, mode = args
        client(Path(cache), Path(location), pin, Path(dest), day, mode)
