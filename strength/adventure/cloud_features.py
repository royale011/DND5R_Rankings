"""Measure the same three feature substitutions through the actual return, not just the call."""

import sys
from pathlib import Path

from . import cloud_custody as custody
from . import rejoin
from .chain_catalog import require
from .validation import digest


def cases(root, inputs):
    for q in custody.back.cases(root, inputs):
        if q["fireOnly"]:
            continue
        for feature in ("diviner", "evoker", "fiend"):
            yield q | {"feature": feature, "last": True}


def build(root):
    return custody.build(root)


def driver():
    return custody.driver()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    folder = build(root)
    jobs = list(cases(root, rejoin.frozen()))
    require(len(jobs) == 168, "unexpected contacts")
    print(folder.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), folder, driver(), "features", jobs)
