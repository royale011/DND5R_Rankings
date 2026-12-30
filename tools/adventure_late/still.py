"""Apply the read-only identity check to the two original 2E receivers."""

import sys
from pathlib import Path

import cases
import move_history

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import checksum

PINS = {
    "index.json": "56c14cc61ad0c8d8a54ca2226bd780cfdac231d4e545d1ebc9c418e10dda8ed9",
    "doors.mjs": "747b0afa753203e3f9753f92364e616603669339eccc29e5b10c526d9d784f14",
    "2E.mjs": "cf1e6b46c81e64439a5d3657df6afcc03cf8d85f626dbb4192827c6f86381ec5",
}


def build(src, out):
    require(all(checksum(src / k) == v for k, v in PINS.items()), "different reference")
    cases.restrict(out)
    out.mkdir()
    root = out / "programs"
    root.mkdir()
    table = cases.play.read(src / "index.json")
    units = {
        k: move_history.build(src / "programs" / v, root).name for k, v in table.items()
    }
    for fn in ("2E.mjs", "doors.mjs"):
        (out / fn).write_bytes((src / fn).read_bytes())
    (out / "index.json").write_bytes(encode(units))


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:3]))
