"""Independent controls, selected before any comparison. All probabilities remain conditional."""

import sys
from pathlib import Path

import play
from assemble import MODES

from strength.adventure.chain_catalog import require


def tests(rows, day, mode):
    for i, row in enumerate(rows):
        if row["day"] != day:
            continue
        if day != "4C":
            yield (i, mode, 0)
        elif mode != "team":
            yield (i, mode, 1)
        else:
            # For successful unmodified rolls the contingent die is not thrown.
            # Still match all 12 faces with the same opening weight.
            for face in range(1, 13):
                yield (i, mode, face)


def suite(work, root, day, policies):
    require(day in ("2A", "2E", "3A", "doors", "4C"), "scope")
    rows = play.read(work / "catalog.json")
    for mode in policies:
        calls = list(tests(rows, day, mode))
        play.exercise(work, root / mode, calls)


if __name__ == "__main__":
    suite(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4:] or MODES)
