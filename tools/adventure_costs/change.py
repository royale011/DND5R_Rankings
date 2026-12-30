"""Correct the fixed +5 on the signed historical multiple-hand extension of 3A."""

import sys
from pathlib import Path

import batch
import bench


def affected(h):
    return h[1] in (2, 5) or h[2] in (2, 5)


def extra():
    own = set(bench.tasks("3A"))
    return [x for x in batch.all_cases("3A") if affected(x[1]) and x not in own]


if __name__ == "__main__":
    a, b, c = map(Path, sys.argv[1:])
    bench.execute(a, b, c, "3A", "Cleric", extra(), per=4)
    print("complete")
