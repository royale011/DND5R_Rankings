"""Self-contained 1A evidence viewer, separated by decision and population."""

import json
import sys
from pathlib import Path

from .adventure import advance_report as report
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/advance.html"
PAGE = ROOT / "docs/weight-preview/advance.html"


def model(folder=report.PUBLIC):
    meta = report.public(folder)

    def extract(name, keys, fields, **filters):
        out = {}
        for r in report.read(folder / (name + ".csv")):
            if any(r[k] != v for k, v in filters.items()):
                continue
            label = "/".join(r[k] for k in keys)
            require(label not in out, "repeated row")
            out[label] = {k: int(r[k]) for k in fields}
        return out

    light = extract(
        "summary",
        ("grid", "case", "plan"),
        ("n", "ready", "control", "wolf", "unlit", "rally", "open", "lost", "out", "heldOpen"),
        seat="all",
    )
    paired = extract(
        "paired",
        ("grid", "case", "plan"),
        ("n", "unlitFull", "unlitRef", "controlFull", "controlRef", "controlGap"),
        source="all",
    )
    armor = extract(
        "slots",
        ("grid", "case", "slots", "policy"),
        ("n", "cast", "held", "targeted", "hit", "wizardDead", "dead", "missiles", "shield"),
    )
    require(
        len(light) == len(paired) == 24 and light.keys() == paired.keys() and len(armor) == 48,
        "partial comparison",
    )
    return {"primary": meta["primary"], "light": light, "paired": paired, "armor": armor}


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@DATA@@") == 1, "model placeholder")
    return s.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale advance page")
