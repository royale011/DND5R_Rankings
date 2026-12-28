"""Preserve every opening and check policy and implementation changes separately."""

import sys
from pathlib import Path

import depart
import field
import sites

from strength.adventure.chain_catalog import require
from strength.storage import ROOT


def schedule():
    return [{"seed": n, "whole": True} for n in range(1, 65)]


def run(root, work):
    require(not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()), "new results")
    base = sites.prepare(root)["3B"]
    for method in ("legacy", "after", "light", "cover"):
        reference = None
        for i, phase in enumerate(
            ("slow", "all", "test") if method != "after" else ("slow", "all", "test", "all", "slow")
        ):
            lab = work / method / str(i)
            prog = depart.derive(base, phase, method)
            cases = schedule()
            if i in (3, 4):
                cases.reverse()
            item = field.trial(lab, "3B", prog, cases, 1)
            if reference is not None:
                field.same(reference, item)
            else:
                reference = item
            print(method, phase, i, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
