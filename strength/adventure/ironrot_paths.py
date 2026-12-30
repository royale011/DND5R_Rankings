"""Local, conditional paths on map 4.3. Confirmed movement is distinct from an available path."""

import json
import subprocess
from pathlib import Path

from .chain_catalog import require
from .grid_policy import choose, consistent


def audit(mode, depth, paths):
    require(len(paths) == 4 and depth in ("85", "100"), "missing shaft")
    for i, r in enumerate(paths):
        x = (i % 2) * 5
        z = int(depth)
        boundary = -5 if x == 0 else 10
        top = [[x, 5, z]] if i < 2 else [[boundary, 10, z], [x, 5, z]]
        route = top + [[x, 0, y] for y in range(z, -1, -5)] + [[j, 0, 0] for j in range(x - 5, -31, -5)]
        require(
            r["cells"] == route
            and r["start"] == route[0]
            and r["guard"] == [boundary, 5 if i < 2 else 15, z],
            "unexpected approach",
        )
        expected = ["floor"] * len(top) + ["shaft"] * (z // 5) + ["rubble"] * (5 + x // 5) + ["outside"]
        require(r["steps"] == expected, "unexpected corridor")
        # Only one diagonal anywhere on this particular descent, no parity reset required.
        consistent(r["costs"] == [5] * len(expected) and r["reach"] == 5, "mismatched movement price")


def build():
    batches = json.loads(
        subprocess.check_output(["node", str(Path(__file__).with_suffix(".mjs"))], timeout=15)
    )
    for b in batches.values():
        require(b.keys() == {"85", "100"}, "depth control")
    return batches, choose(batches, audit)
