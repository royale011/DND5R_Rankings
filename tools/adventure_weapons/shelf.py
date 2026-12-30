"""Keep the validated Fighter receipts together outside sync. No classes are deserialized."""

import json
import lzma
import sys
import zlib
from pathlib import Path

import cohorts as c
import hot

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum


def entries(record):
    expected = {
        (i, b, g)
        for i in c.JOBS
        for b in ("dex", "str")
        for g in ("square", "alternating")
    }
    require(
        record["method"] == "parent" and not record["rankEligible"], "not a baseline"
    )
    for i, b, g, *_, stamp in record["rows"]:
        require((i, b, g) in expected, "out of bounds or duplicate")
        expected.remove((i, b, g))
        yield hot.name(i, b, g), stamp
    require(not expected, "missing entry")


def seal(src, base, file):
    c.protect(file)
    record = hot.receipt(src)
    hot.verify(record, src, base)
    with file.open("xb") as binary, lzma.open(binary, "wb", preset=3) as output:
        output.write(encode(record) + b"\n")
        for name, stamp in entries(record):
            require(checksum(src / name) == stamp, "new material")
            data = zlib.decompress((src / name).read_bytes())
            require(b"\n" not in data, "not compact records")
            output.write(data + b"\n")
    print("sealed", checksum(file), file.stat().st_size, flush=True)


def recover(file, expected, dst):
    c.protect(dst)
    require(
        checksum(file) == expected and not dst.exists(),
        "foreign shelf or occupied output",
    )
    with lzma.open(file) as body:
        record = json.loads(next(body))
        dst.mkdir()
        # Write the index last so a partial restoration cannot be used.
        for name, stamp in entries(record):
            line = next(body)
            require(line.endswith(b"\n"), "truncated")
            path = dst / name
            path.write_bytes(zlib.compress(line[:-1], 3))
            require(checksum(path) == stamp, "unable to reconstruct archive exactly")
        require(not body.read(1), "unexpected records")
        (dst / "result.json").write_bytes(encode(record))
    print("recovered", checksum(dst / "result.json"), flush=True)


if __name__ == "__main__":
    action, x, y, z = sys.argv[1:]
    if action == "seal":
        seal(Path(x), Path(y), Path(z))
    else:
        require(action == "recover", "unknown action")
        recover(Path(x), y, Path(z))
