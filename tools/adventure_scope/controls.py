"""Paid alternatives, including prior deployments and a loaned component pouch."""

import sys
from pathlib import Path

import batch
import fire

from strength.adventure.chain_catalog import require


def controls(cache, storage, active):
    batch.check(storage)
    storage.mkdir()
    plans = batch.cases("2A")
    for label, choices in [
        ("fire", [(0, 1, 0, 0), (0, 3, 0, 0), (0, 0, 1, 0), (0, 2, 1, 0)]),
        ("pouch", [(0, 0, 1, 0), (0, 2, 1, 0)]),
    ]:
        path = storage / (label + "-code")
        fire.setup(active, path, pouch=label == "pouch")
        entries = [(ids, c) for ids in plans if ids[0] >= 96 for c in choices]
        batch.execute(cache, path, storage / label, "2A", "brief", entries, 6)
    base = [(ids, (0, 0 if ids[0] < 96 else 2, 0, 0)) for ids in plans]
    # Include the fixed opening for both grids regardless of outcome.
    # Extend the paired audit to every recorded change of action, not
    # just successful rescues. These are contrasts, never scored draws.
    from reconcile import unpack

    panel = unpack(storage.parent / "2A-original.xz")
    require(len(panel) == 7680, "required action log")
    base = sorted(
        set(base)
        | {((i,), tuple(card)) for i, card, *_, signals, a, b in panel if signals[1]}
    )
    batch.execute(cache, active, storage / "independent", "2A", "spend", base, 4)
    for arm in ("parent", "orders", "fixed"):
        jobs = [(ids, (0, 0, 0, 0)) for ids in batch.cases("3A")]
        batch.execute(cache, active, storage / arm, "3A", arm, jobs, 1)
    print("complete", flush=True)


if __name__ == "__main__":
    controls(*map(Path, sys.argv[1:]))
