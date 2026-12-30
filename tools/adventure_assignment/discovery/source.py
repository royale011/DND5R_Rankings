"""Archive reader for writer and later verifier. Keep out of the proposal process."""

import gzip
import json
import os
import sys
import tarfile
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

DOC = ROOT / "docs/work-notes/assignment-20261230"
GRIDS = ("square", "alternating")


def inputs(archive):
    prior = json.loads((DOC / "evidence.json").read_bytes())
    expected = {b: h for kind, b, h, *_ in prior["runs"] if kind == "current"}
    with tarfile.open(archive, "r:") as t:
        for i, label in enumerate(("A", "B")):
            root = f"choice-price/priceMain{label}/"
            meta = json.load(t.extractfile(root + "done.json"))
            require(
                meta["kind"] == "current"
                and meta["protocol"] == prior["protocol"]
                and meta["wave"] == i
                and digest(meta["receipts"]) == expected[i]
                and len(meta["receipts"]) == 286,
                "other archive",
            )
            for pos, (j, h) in enumerate(meta["receipts"]):
                data = json.loads(
                    gzip.decompress(t.extractfile(root + str(j) + ".gz").read())
                )
                require(
                    j == 286 * i + pos == data[0]
                    and digest(data) == h
                    and len(data[2]) == 82
                    and {(x[0], x[1]) for x in data[2]}
                    == {(k, m) for k in range(41) for m in GRIDS},
                    "other opening",
                )
                yield data


def project(view, grid):
    require(grid in GRIDS and len(view["view"]) == 4, "other grid or size")
    start, middle, free = view["route"]
    require(
        sorted(start) == sorted([[0, 5, 85], [5, 5, 85], [-5, 10, 85], [10, 10, 85]])
        and view["key"] in range(4),
        "unsupported formation",
    )
    bodies = []
    for i, (a, b, z, card) in enumerate(
        zip(start, middle, free, view["view"], strict=True)
    ):
        require(
            b == [max(0, min(a[0], 5)), a[1], 85]
            and 0 < card[0] <= card[1]
            and type(z) is int
            and z >= 0,
            "missing contact",
        )
        # Live source 'meeting' already required awake, active, unrestrained and not prone.
        # In this episode, each such person has a turn in the original attempt queue.
        can_act = card[0] > 0
        bodies.append([i, a, b, card[2], z, can_act, can_act])
    return [view["key"], grid == "alternating", bodies]


def write(archive, out):
    with out.open("xb") as f:
        for j, _, rows in inputs(archive):
            for row in rows:
                if row[-2] is not None:
                    f.write(encode(project(row[-2], row[1])) + b"\n")
        f.flush()
        os.fsync(f.fileno())


if __name__ == "__main__":
    write(*(Path(s) for s in sys.argv[1:]))
