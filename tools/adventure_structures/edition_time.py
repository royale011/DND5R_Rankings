"""Time immutable bundle materialisation and count prior redundant reads."""

import sys
import time
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, verify_bundle

from strength.adventure.verified_bytes import read_edition


def previous(d):
    return {n: (d / n).read_bytes() for n in verify_bundle(d, d.name)}


def measure(path):
    expected = previous(path)
    samples = []
    for j in range(12):
        row = {}
        for method in (
            [previous, read_edition] if j % 2 == 0 else [read_edition, previous]
        ):
            tick = time.perf_counter()
            result = method(path)
            row[method.__name__] = (time.perf_counter() - tick) * 1000
            require(
                list(result) == list(expected) and result == expected, "changed data"
            )
        samples.append(row)
    return {
        "program": path.name,
        "count": len(expected),
        "bytes": sum(map(len, expected.values())),
        "trials": samples,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes(encode([measure(Path(p)) for p in sys.argv[2:]]))
