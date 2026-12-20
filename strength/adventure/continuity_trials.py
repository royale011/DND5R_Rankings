"""Physical-core replays of the route into chapter 10. No cross-level points."""

import gzip
import sys
from pathlib import Path

from strength.storage import ROOT

from . import continuity_edition as edition
from .chain_catalog import require
from .grid_policy import MODES
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

PARTIES = ("same", "control", "history")
SEEDS = tuple(n + i for n in (82541001, 90863001) for i in range(32))


def questions(party):
    # Cycle through every starting geyser. These are five alternative
    # adjudications of the same opening, not five new independent days.
    if party == "same":
        return [
            {"second": second, "seed": s, "rest": False, "phase": ph, "care": care, "dash": dash}
            for s in SEEDS
            for second in (1, 2, 3)
            for ph in range(5)
            for care, dash in ((True, True), (False, False), (False, True), (True, False))
        ]
    return [
        {"second": 1, "seed": s, "rest": pause, "phase": 0, "care": True, "dash": True}
        for s in SEEDS
        for pause in (False, True)
    ]


def run(root, out, n):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, out)) and 1 <= n <= 16,
        "external run",
    )
    out.mkdir()
    root.mkdir(exist_ok=True)
    inputs = edition.inputs(root)
    meta = {"parents": {k: v.name for k, v in inputs.items()}, "files": {}, "runtime": {}}
    for mode in MODES:
        for who in PARTIES:
            p = edition.earlier(root, inputs, mode, who)
            tag = who + "-" + mode
            expected = questions(who)
            data = jobs([*NODE, str(p / "adventure/continuity_driver.mjs")], expected, n, 6)
            require([r["q"] for r in data] == expected, "different sample")
            verify_bundle(p, p.name)
            meta["files"][tag] = digest(data)
            meta["runtime"][tag] = p.name
            (out / (tag + ".gz")).write_bytes(gzip.compress(encode(data), compresslevel=4, mtime=0))
            print(tag, len(data), sum(r["reached"] for r in data), meta["files"][tag], flush=True)
    (out / "manifest.json").write_bytes(encode(meta))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
