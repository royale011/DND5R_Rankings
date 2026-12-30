"""Read the site-checked archive by block without re-encoding every packet."""

import subprocess
import sys
import time
from pathlib import Path

import bank
import batch
import branch
import disk
import ledger
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum

HERE = branch.HERE


def pack(base, dest, proof):
    ledger.check_space(dest, bank.LIMIT * 2)
    begin = time.perf_counter()
    cmd = ["node", HERE / "blocks.mjs"]
    pin = subprocess.check_output([*cmd, "save", base, dest], text=True).strip()
    middle = time.perf_counter()
    subprocess.run([*cmd, "extract", dest, proof, pin], check=True)
    for fn in ("manifest.json", "frames.bin"):
        require((base / fn).read_bytes() == (proof / fn).read_bytes(), "archive not invertible")
    return {
        "pin": pin,
        "pack": middle - begin,
        "read": time.perf_counter() - middle,
        "bytes": (dest / "blocks.bin").stat().st_size,
        "rankEligible": False,
    }


def load(folder, pin):
    file = folder / "directory.json"
    require(
        not file.is_symlink() and file.stat().st_size < 1 << 20 and checksum(file) == pin,
        "unknown directory",
    )
    info = play.read(file)
    for fn, k in (("manifest.json", "source"), ("blocks.bin", "data")):
        p = folder / fn
        require(
            not p.is_symlink() and p.stat().st_size < bank.LIMIT and checksum(p) == info[k],
            "invalid body",
        )
    doc = play.read(folder / "manifest.json")
    require(
        info["v"] == doc["v"] == 1
        and doc["setup"] == branch.CACHE
        and doc["readers"] == bank.readers()
        and not doc["rankEligible"],
        "stale bank",
    )
    require(
        bank.check(doc["index"], review.index(review.load(review.DEST))[1]) == doc["bytes"],
        "incorrect unpacked length",
    )
    return info, doc


def reader(info, doc):
    def extract(world, day, folder, dest, driver):
        require(doc["index"]["setup"] == play.read(world / "setup.json"), "wrong key")
        text = batch.prepare(world, day).replace("readPart", "readSlice")
        require(text.count("readSlice") == 2, "unsupported interface")
        driver.write_text(text)
        (dest / "parcel.mjs").write_bytes(
            (world / "parcel.mjs").read_bytes() + (HERE / "buffer.inc").read_bytes()
        )
        (dest / "packing.mjs").write_bytes((world / "packing.mjs").read_bytes())
        sources = {}
        with (folder / "blocks.bin").open("rb") as body:
            for k, item in enumerate(info["book"]):
                n = item["size"]
                ids = item["ids"]
                require(
                    0 < n <= bank.LIMIT
                    and 1 <= len(ids) <= 8
                    and sum(item["lengths"]) <= bank.LIMIT,
                    "block out of bounds",
                )
                part = body.read(n)
                if not set(ids).intersection(bank.IDS[day]):
                    continue
                block = dest / f"{k}.z"
                block.write_bytes(part)
                require(checksum(block) == item["address"], "unexpected block")
                pos = 0
                for i, size in zip(ids, item["lengths"], strict=True):
                    require(i not in sources and size > 0, "double allocation")
                    sources[i] = {
                        "file": str(block),
                        "address": {"at": pos, "size": size, "hash": item["address"]},
                    }
                    pos += size
            require(not body.read(1), "extra data")
        return sources

    return extract


def run(cache, folder, pin, dest, day, mode, reverse=False):
    require(day in bank.IDS and mode in ("team", "fixed"), "unsigned capability")
    ledger.check_space(dest, 1 << 30)
    dest.mkdir(mode=0o700)
    begin = time.perf_counter()
    info, doc = load(folder, pin)
    world = dest / "runtime"
    disk.build(cache, world)
    ids = [i for b in info["book"] for i in b["ids"] if i in bank.IDS[day]]
    require(sorted(ids) == bank.IDS[day], "missing position")
    if reverse:
        ids.reverse()
    ready = time.perf_counter()
    batch.run(
        world,
        dest / "output",
        ids,
        mode,
        folder,
        width=8 if day == "doors" else 1,
        blocks=reader(info, doc),
    )
    timing = {
        "total": time.perf_counter() - begin,
        "prepared": ready - begin,
        "day": day,
        "pin": pin,
        "reverse": reverse,
        "index": checksum(dest / "output/index.json"),
        "rankEligible": False,
    }
    (dest / "timing.json").write_bytes(encode(timing))
    print(timing, flush=True)


if __name__ == "__main__":
    op, *args = sys.argv[1:]
    if op == "save":
        home = Path(args[0])
        bank.save(home / "frozen", home / "raw-bank")
        report = pack(home / "raw-bank", home / "blocks", home / "round-trip")
        (home / "storage.json").write_bytes(encode(report))
        print(report)
    else:
        require(op == "run", "expected save or run")
        cache, folder, pin, dest, day, mode = args
        run(Path(cache), Path(folder), pin, Path(dest), day, mode)
