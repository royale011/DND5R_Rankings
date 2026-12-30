"""Size sensitivity of *verified observations*. Never charge cache hits the full game."""

from __future__ import annotations
import sys, hashlib, gzip
from pathlib import Path

from strength.storage import ROOT
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest


if __package__:
    from .outcomes import xz
else:
    from outcomes import xz


def signed_work(root):
    import batch

    observed = xz(ROOT / "docs/work-notes/sight-20261228/returns.xz")["arms"]
    files = []
    for key, tag in [("town", "2A"), ("road", "3A")]:
        for v in observed[tag]:
            files.append(
                (
                    encode([tag, v[0], v[1]]),
                    bytes.fromhex(v[-1]),
                    batch.file(root / "sight" / key, v[0], v[1]),
                )
            )
    source = root / "day/ref/2E-fast"
    history = []
    for p in sorted(source.glob("*/*.gz")):
        h = hashlib.sha256(gzip.decompress(p.read_bytes())).digest()
        key = p.relative_to(source).as_posix()
        history.append([key, h.hex()])
        files.append((encode(["2E", key]), h, p))
    require(
        digest(history)
        == "8239d3a7d8a4bd910b0a188b07b189d9c71bf3bce219d9c9ad5b86c1adef3299"
        and len(files) == len(set(r[0] for r in files)) == 680,
        "different signed cohort",
    )
    return files


def export(root, full, paired):
    files = signed_work(root)
    for folder, first in ((full, 0), (paired, 384)):
        ledger = []
        for j, (k, d, p) in enumerate(files):
            if j < first:
                continue
            payload = p.read_bytes()
            raw = gzip.decompress(payload)
            require(
                hashlib.sha256(raw).digest() == d
                and not any(
                    x in raw.lower()
                    for x in (
                        b"/home/",
                        b"users/",
                        b"homebrew",
                        b"nero-",
                        b"/tmp/",
                        b"api_key",
                    )
                ),
                "unsigned/private payload",
            )
            ledger.append([j, k.hex(), d.hex()])
            with (folder / f"{j}.gz").open("xb") as out:
                out.write(payload)
        (folder / "ledger.json").write_bytes(encode(ledger))


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:4]))
