"""Restore the signed Seagrow trial from actual source characters, outside the project."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import seagrow_blackout as encounters
from . import seagrow_crossing as cross
from . import seagrow_kit as supplies
from . import seagrow_limits as reach
from . import seagrow_pursuit as pursuit
from . import seagrow_rescue as rescue
from .chain_catalog import require
from .departure import seagrow_opening
from .validation import verify_bundle


def build(work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external folder")
    work.mkdir()
    root = work / "cave"
    initial = seagrow_opening.build(root)
    for name in ("limits", "kit", "pursuit", "crossing"):
        (root / name).mkdir()
    archive = rescue.load(rescue.RAW)["paths"]
    for who, p in initial.items():
        path = root / "limits" / reach.edition(p, root / "limits", True)
        path = root / "kit" / supplies.edition(path, root / "kit", False)
        path = root / "pursuit" / pursuit.edition(path, root / "pursuit")
        path = root / "crossing" / cross.edition(path, root / "crossing")
        require(path.name == archive[who], "wrong original assignment")
        verify_bundle(path, path.name)
    base = work / "original"
    require(rescue.assemble(base, root) == encounters.seagrow_rescue_report.EXPECTED, "unmatched rescue")
    spec = encounters.setup(work / "held", base)
    print(spec["paths"], len(spec["records"]))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
