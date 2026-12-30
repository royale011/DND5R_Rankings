"""Re-run the entire old crossing panel with one shared F1 floor."""

import argparse
from pathlib import Path

from . import corridor_trials as parent
from .cove_eye_edition import install
from .live_pilot import HERE, sha


def corrected(base):
    body = parent.native.files(base)
    install(body, "adventure/corridor_target.mjs", [("y = -14;", "y = -12;")])
    install(
        body,
        "adventure/icecrown_finish_policy.mjs",
        [("let y=-14;y<=-8;", "let y=-12;y<=-8;")],
    )
    return parent.native.seal(base.parent, body)


def build(root):
    return {k: corrected(v) for k, v in parent.build(root).items()}


def label():
    return {
        "rankEligible": False,
        "parent": parent.label(False),
        "rule": sha((HERE / "hall_bounds.py").read_bytes()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    parent.receipt.parent.earlier.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(),
        parent.scripts(),
        build,
        parent.schedule,
        parent.key,
    )
