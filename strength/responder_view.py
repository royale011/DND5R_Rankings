"""Read only the published, paired observations. No scoring function lives in the browser."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure import responder_report as r
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/responder.html"
TEMPLATE = ROOT / "strength/weight-preview/responder.html"


def model(root=r.PUBLIC):
    meta = r.public(root)

    def cells(name, fields, *keys):
        parts = {}
        for row in r.read(root / (name + ".csv")):
            if name == "paired" and (row["source"] != "all" or row["faceMode"] == "cover"):
                continue
            if name == "shared" and row["cohort"] != "all":
                continue
            key = "/".join(row[k] for k in keys)
            require(key not in parts, "duplicate panel")
            parts[key] = [float(Fraction(row[k])) for k in fields.split()]
        return parts

    arrivals = cells(
        "arrival",
        "n seeds face total short noPool patrolSight patrolShots report surge deaths",
        "option",
        "grid",
        "faceMode",
        "level",
        "arm",
    )
    pairs = cells(
        "paired",
        "n delta changed fullOnly refOnly deltaMin deltaMax "
        + " ".join(
            a + "_" + k + s
            for a in ("local", "fill")
            for k in ("delivered", "confirmed", "deaths", "open")
            for s in ("Full", "Ref")
        )
        + " local_gap fill_gap roadN roadDelta roadFull roadRef",
        "option",
        "grid",
        "faceMode",
        "level",
        "case",
    )
    common = cells(
        "shared", "n delivered deaths subjectDeaths cleared", "option", "case", "arm", "grid", "side"
    )
    require((len(arrivals), len(pairs), len(common)) == (720, 720, 160), "incomplete panel")
    return {"primary": meta["primary"], "posts": arrivals, "pairs": pairs, "common": common}


def render():
    text = TEMPLATE.read_text()
    require(text.count("@@DATA@@") == 1, "bad template")
    return text.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale page")
