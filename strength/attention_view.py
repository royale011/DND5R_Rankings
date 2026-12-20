"""A local inspector of matched VEoR outcomes. No link to ranking weights."""

import argparse
import json

from .adventure import ritual_results as reviewed
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/attention.html"
TEMPLATE = ROOT / "strength/weight-preview/attention.html"


def model():
    reviewed.public()

    def table(file, fields):
        out = {}
        for row in rows(reviewed.PUBLIC / file):
            k = "/".join(row[s] for s in ("plan", "enemy", "part", "arm", "mode"))
            require(k not in out, "duplicate condition")
            out[k] = {n: int(row[n]) for n in fields.split()}
        return out

    a = table(
        "paired.csv",
        "start left right both originalOnly otherOnly allOriginal allOther wonFull wonRef wonNet beforeFull beforeRef deathFull deathRef deadFull deadRef handsFull handsRef timeoutFull timeoutRef wonAdded wonLost",
    )
    b = table("summary.csv", "entered won strict strictWon saved lost hands ties redirect")
    require(len(a) == 504 and len(b) == 630, "incomplete comparison matrix")
    for key, v in a.items():
        require(
            v["both"] > 0 and v["wonNet"] == v["wonFull"] - v["wonRef"] == v["wonAdded"] - v["wonLost"],
            "unpaired score",
        )
        own = key.split("/")
        own[-2] = "full"
        w = b["/".join(own)]
        require(w["entered"] == v["left"] and b[key]["entered"] == v["right"], "wrong team")
    return {"pairs": a, "teams": b}


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@DATA@@") == 1, "template")
    return s.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=str)
    args = p.parse_args()
    if args.output:
        from pathlib import Path

        Path(args.output).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild the target comparison")
