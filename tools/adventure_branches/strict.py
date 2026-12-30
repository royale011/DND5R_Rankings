"""Catch unexpected opportunities inside the intervals the fast runner skipped."""

import sys
from pathlib import Path

import assemble
import matrix
import play

from strength.adventure.chain_catalog import require


def compare(work, out):
    cases = play.read(work / "catalog.json")
    for m in assemble.MODES:
        rows = list(matrix.tests(cases, "3A", m))
        play.exercise(work, out / m, rows[::-1], slow=True)
        for i, _, f in rows:
            rel = m + "/" + str(i) + "-" + m + "-" + str(f) + ".gz"
            require(
                play.data(out / rel) == play.data(work / "junction" / rel),
                ("missed movement", i, m),
            )


if __name__ == "__main__":
    compare(*map(Path, sys.argv[1:3]))
