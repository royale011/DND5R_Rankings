"""Measure complete, independent runs sharing one Node startup. Never share a Session."""

import sys
from pathlib import Path

import dispatch
import paired
import street

from strength.adventure.chain_catalog import require
from strength.storage import ROOT

WIDTHS = {"2E": 4, "4A": 16, "2A": 3}


def try_plan(root, dest, day, width, reverse):
    return paired.one(
        root,
        day,
        dest,
        width,
        reverse,
        upgrade=street.derive if day == "2A" else dispatch.derive,
        series=day == "2E",
    )


def run(root, base):
    require(not base.resolve().is_relative_to(ROOT.resolve()), "outside")
    for day, n in WIDTHS.items():
        for i, back in enumerate([False, True]):
            try_plan(root, base / day / str(i), day, n, back)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
