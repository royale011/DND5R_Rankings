"""Read only measured whole-route outcomes, without scoring a virtual best run."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure import junction_post as guard
from .adventure import junction_report as trial
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/junction.html"
TEMPLATE = ROOT / "strength/weight-preview/junction.html"
FIELDS = (
    "n",
    "cargo",
    "escort",
    "cargoUnknown",
    "open",
    "informed",
    "restAtClue",
    "tookdirect",
    "tookpursue",
    "tookdeliver",
    "tookregroup",
    "tooklost",
    "safe",
    "dead",
    "unknown",
    "rescued8",
    "fast",
    "total",
    "front",
    "pit",
    "newFit",
)


def model(folder=trial.PUBLIC):
    meta = guard.public(folder)
    read = trial.parent.prior.data
    cases = {}
    for t in read(folder / "teams.csv"):
        key = "/".join(t[k] for k in ("level", "grid", "part", "model"))
        sample = cases.setdefault(key, {})
        require(t["side"] not in sample, "repeated team")
        sample[t["side"]] = [int(t[f]) if t[f] else None for f in FIELDS]
    for t in read(folder / "paired.csv"):
        key = "/".join(t[k] for k in ("level", "grid", "part", "model"))
        sample = cases[key]
        idx = FIELDS.index("total")
        require(
            sample["full"][idx] - sample["ref"][idx] == int(t["totalNet"]) and "limits" not in sample,
            "different delta",
        )
        sample["limits"] = [int(t[k]) for k in ("totalNet", "low", "high")]
    for t in read(folder / "partition.csv"):
        key = "/".join(t[k] for k in ("level", "grid", "part", "model"))
        sample = cases[key]
        require(
            int(t["observed"]) == sample["limits"][0]
            and int(t["role2"]) + int(t["choice2"]) == 2 * int(t["observed"]),
            "unbalanced order",
        )
        sample["orders"] = [
            int(t[k]) for k in ("fullOrder", "refOrder", "unmatched", "fullEarly", "refEarly")
        ]
    watch = {}
    for t in read(folder / "sentries.csv"):
        key = "/".join(t[k] for k in ("side", "level", "approach", "alert", "tiePC", "support"))
        require(key not in watch, "duplicate post")
        watch[key] = [
            format(float(Fraction(t[k])), ".2%")
            for k in ("allSurprised", "rogueFirst", "anyFirst", "twoFirst")
        ]
    require(
        len(cases) == 12 * len(trial.ARMS)
        and all("limits" in r for r in cases.values())
        and len(watch) == 96,
        "missing choices",
    )
    return {"cases": cases, "names": FIELDS, "watch": watch, "primary": meta["primary"]}


def render():
    html = TEMPLATE.read_text()
    require(html.count("@@DATA@@") == 1, "invalid page template")
    return html.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild junction page")
