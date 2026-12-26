"""Confirm the 16/16 high-rank result on 48 additional paired west-encounter draws."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_repeat as prior
from .chain_catalog import require
from .validation import digest

PARENT = "00f66dd4f6af44cf9a9d33f3d76a54d2a58b3a311b5f71d1d596c980aea3c5e0"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "repeats changed")
    return p


def driver():
    return prior.driver()


def cases(records):
    base = [
        q
        for q in prior.cases(records)
        if q["retry"] == 0 and q["chosen"] in ("rested", "press")
    ]
    for i in range(17, 65):
        for q in base:
            yield q | {"retry": i}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "confirm", list(cases(rejoin.frozen()))
    )
