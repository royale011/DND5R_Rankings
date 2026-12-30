"""Compare archival sizes on exact returned bytes. No extrapolated row is a result."""

import base64
import gzip
import io
import json
import sys
import time
import zlib
from pathlib import Path

import vault

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT


def raw(p):
    return json.loads(p.read_bytes())


def sources(run):
    for k in (
        "rebuilt/score-basis.sqlite3",
        "rebuilt/baseline.sqlite3",
        "named/build-roster.sqlite3",
        "named/build-score-basis.sqlite3",
    ):
        p = run / "basis" / k
        yield k.split("/")[-1], p, 1, raw(run / "basis/measured.json")["version"]
    road = raw(run / "road/cases.json")
    proof = raw(run / "road/comparison.json")["rows"][0]["rows"]
    expected = sorted(
        (key, hashed) for _, _, signatures, _ in proof for key, hashed, _ in signatures
    )
    require(
        expected == [(i, digest([r])) for i, r in enumerate(road)] and len(road) == 16,
        "different road cases",
    )
    for r in road:
        require(r["rankEligible"] is False, "ranking data")
    yield "3A", encode(road), len(road), digest([r["spec"] for r in road])
    full = []
    checks = raw(run / "vecna/measure.json")
    for row in checks:
        if row["width"] != 9:
            continue
        d = run / "vecna" / ("trace-" + row["role"] + "-chapter-9")
        visits = [
            json.loads(gzip.decompress(base64.b64decode(r, validate=True)))
            for i in range(0, row["count"], 9)
            for r in raw(d / f"{i}.json")
        ]
        require(digest(visits) == row["trace"], "mismatched Vecna path")
        full.extend(visits)
    require(len(full) == 720, "wrong sample")
    yield "4E@20", encode(full), len(full), digest(checks)
    trials = run / "crown"
    controls = raw(trials / "timing.json")
    tape = sorted(row for f in (trials / "full-1").glob("*.json") for row in raw(f))
    require(digest(tape) == controls["measure"][0]["complete"], "different throne records")
    yield "throne", encode(tape), sum(len(v[-1]) for v in tape), controls["cards"]
    extra = sorted(r for f in (trials / "full-hold").glob("*.json") for r in raw(f))
    require(digest(extra) == controls["alternate"][0]["complete"], "wrong control")
    yield "throne-hold", encode(extra), sum(len(v[-1]) for v in extra), controls["cards"]


def size_test(run, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "external fresh output",
    )
    folder.mkdir()
    stats = []
    for name, value, n, binding in sources(run):
        packet = value if isinstance(value, bytes) else value.read_bytes()
        row = {
            "source": name,
            "n": n,
            "binding": binding,
            "raw": len(packet),
            "digest": vault.sha(packet),
        }
        for method in (1, 3, 9, "legacy"):
            start = time.perf_counter()
            fn = (
                (lambda b: zlib.compress(b, 6))
                if method == "legacy"
                else (lambda b, m=method: vault.codec(b, m))
            )
            blocks = [fn(packet[i : i + vault.BLOCK]) for i in range(0, len(packet), vault.BLOCK)]
            elapsed = time.perf_counter() - start
            decoded = b"".join(
                zlib.decompress(b)
                if method == "legacy"
                else vault.unpack(b, len(packet[i * vault.BLOCK : (i + 1) * vault.BLOCK]))
                for i, b in enumerate(blocks)
            )
            require(decoded == packet, "different bytes")
            row[str(method)] = [sum(map(len, blocks)), round(elapsed, 5)]
        stats.append(row)
        print(name, n, len(packet), [row[k][0] for k in ("1", "3", "9", "legacy")], flush=True)
    (folder / "measure.json").write_bytes(encode(stats))
    return stats


def store_test(run, folder):
    summary = []
    with vault.Store(folder / "cache", temporary=True) as out:
        for name, value, n, binding in sources(run):
            # Large streams are batched into bounded chunks. All caller bytes
            # survive even when they contain no compressible data.
            identity = {"subject": name, "version": binding, "rows": n}
            start = time.perf_counter()
            with io.BytesIO(value) if isinstance(value, bytes) else value.open("rb") as stream:
                key, meta = out.save(stream, identity, 3)
            first = time.perf_counter() - start
            used = out.used
            with io.BytesIO(value) if isinstance(value, bytes) else value.open("rb") as stream:
                again, _ = out.save(stream, identity, 3)
            require(key == again and used == out.used, "duplicate storage")
            summary.append(
                {
                    "source": name,
                    "key": key,
                    "context": identity,
                    "size": meta["size"],
                    "sha256": meta["digest"],
                    "seconds": round(first, 5),
                }
            )
    new = vault.Store(folder / "cache", temporary=True)
    for row, (_, value, _, _) in zip(summary, sources(run), strict=True):
        with io.BytesIO(value) if isinstance(value, bytes) else value.open("rb") as stream:
            for block in new.read(row["key"], row["context"]):
                require(block == stream.read(vault.BLOCK), "changed reconstruction")
            require(not stream.read(1), "insufficient length")
    answer = {
        "objects": out.installed,
        "hits": out.hit,
        "used": out.used,
        "inputs": summary,
        "rankEligible": False,
    }
    (folder / "store.json").write_bytes(encode(answer))
    print("verified", out.installed, out.hit, out.used, flush=True)


if __name__ == "__main__":
    run, dest = map(Path, sys.argv[1:])
    size_test(run, dest)
    store_test(run, dest)
