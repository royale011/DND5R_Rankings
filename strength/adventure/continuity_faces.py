"""Cover the 20 natural rolls of the only check in the chosen T5 policy."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import continuity_column as mission
from .chain_catalog import require
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

# First seeds of the pinned native die to produce 1,2,...,20.
SEEDS = (11, 16, 1, 31, 28, 62, 12, 21, 50, 10, 77, 7, 6, 5, 2, 22, 8, 20, 4, 3)


def questions():
    return [
        {"seed": n, "term": "bargain", "spokesperson": s, "feet": 60}
        for s in ("rogue", "warlock")
        for n in SEEDS
    ]


def run(root, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, out)),
        "external workers",
    )
    out.mkdir()
    for current in (True, False):
        p = mission.build(root, current)
        qs = questions()
        data = []
        for i in range(0, len(qs), n):
            rows = jobs([*NODE, str(p / "continuity_column.mjs")], qs[i : i + n], n, 1)
            data.extend(rows)
            print(current, len(data), flush=True)
        require(
            [r["q"] for r in data] == qs
            and all(r["price"]["faces"] == [i % 20 + 1] for i, r in enumerate(data)),
            "missing die",
        )
        verify_bundle(p, p.name)
        (out / ("camp" if current else "old")).write_bytes(encode({"program": p.name, "results": data}))
        print(p.name, len(data), digest(data), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
