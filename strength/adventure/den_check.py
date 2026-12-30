"""Who was able to answer Yeemik's ultimatum? Do not infer any bargain or rescue."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import field_window as sample
from .chain_catalog import require
from .ritual_trials import load, record
from .stone_days import NODE, jobs
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def run(root, n):
    require(1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()), "external run")
    first = load(root, "1A")
    parent = root / "ambush" / first["program"]
    verify_bundle(parent, parent.name)
    qs = list(sample.cases("1A"))
    out = jobs([*NODE, str(HERE / "den_checkpoint.mjs"), str(parent / "adventure")], qs, n, 2)
    for x, old in zip(out, first["rows"], strict=True):
        require(
            x["q"] == old["q"]
            and x["a"]["final"] == old["result"]["party"]
            and x["a"]["guide"] == old["result"]["goal"][1]
            and x["rolls"] == old["rolls"],
            "unmatched den",
        )
    record(root, "hostage", out)
    print(len(out), digest(out))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
