"""Lane-local integer clocks. Preserve every coordinate and all numeric spelling in the reference."""

import json
import sys
from pathlib import Path

import compare
import vault

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

PATHS = (
    "examination.travel",
    "treatment.fees",
    "treatment.blows",
    "walks",
    "medical",
    "treatment.turns",
    "treatment.band",
    "treatment.aided",
)


def transform(raw, *, inverse):
    items = json.loads(raw)
    require(type(items) is list and 0 < len(items) <= 16, "unknown batch")
    for entry in items:
        for path in PATHS:
            root = entry
            *fields, name = path.split(".")
            for field in fields:
                root = root[field]
            seq = root[name]
            require(
                isinstance(seq, list) and all(isinstance(cell, list) and cell for cell in seq),
                "array missing",
            )
            if not seq:
                continue
            if inverse:
                seq = list(map(list, zip(*seq, strict=True)))
            old = 0
            for record in seq:
                t = record[0]
                require(type(t) is int, "fractional clock must not be delta coded")
                if inverse:
                    old += t
                    record[0] = old
                else:
                    record[0] = t - old
                    old = t
            root[name] = seq if inverse else list(zip(*seq, strict=True))
    return encode(items)


def restore(frame, length, digest_expected):
    require(frame[:1] in (b"A", b"C"), "unsupported framing")
    payload = vault.unpack(frame[1:], length)
    require(len(payload) == length, "wrong block")
    decoded = payload if frame[:1] == b"A" else transform(payload, inverse=True)
    require(vault.sha(decoded) == digest_expected, "lost original bytes")
    return decoded


def package(source, level):
    original = vault.codec(source, level)
    columns = transform(source, inverse=False)
    packed = vault.codec(columns, level) if len(columns) <= vault.BLOCK else None
    if packed and len(packed) < len(original):
        return b"C" + packed, len(columns), len(original)
    return b"A" + original, len(source), len(original)


def measure(folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external output",
    )
    items = compare.load(folder)
    src = encode(items)
    proof = vault.sha(src)
    sizes = []
    previous = json.loads((ROOT / "docs/work-notes/exact-20261228/prices.json").read_bytes())["3A"]
    require(len(src) == previous["raw"] and len(items) == previous["n"], "different receipt scope")
    for level in (3, 9):
        payload, width, prior = package(src, level)
        require(restore(payload, width, proof) == src, "different archive")
        require(
            prior == previous["compact" if level == 9 else "regular"], "baseline or codec changed"
        )
        sizes.append(
            {
                "level": level,
                "stored": len(payload),
                "prior": prior,
                "mode": payload[:1].decode(),
                "expanded": width,
            }
        )
    out.mkdir()
    (out / "columns.json").write_bytes(
        encode(
            {
                "lines": len(items),
                "rows": [digest([q]) for q in items],
                "raw": len(src),
                "sha": proof,
                "sizes": sizes,
                "rankEligible": False,
            }
        )
    )
    print(sizes)


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:3]))
