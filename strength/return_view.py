"""A local reader for 1A's conditional effects, separately from the ranking site."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from strength.storage import ROOT

from .adventure import return_report as report
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/returns.html"
TEMPLATE = ROOT / "strength/weight-preview/returns.html"


def model():
    header = report.public()
    result = {}
    for x in report.load_table("summary"):
        if x["panel"] != "all":
            continue
        key = "/".join(x[k] for k in ("source", "level", "grid"))
        arm = result.setdefault(key, {"road": {}, "scenarios": {}, "pending": {}})
        require(
            x["method"] not in arm["scenarios"] and int(x["n"]) == 512, "bad summary"
        )
        arm["scenarios"][x["method"]] = {
            k: float(Fraction(x[k]))
            for k in [
                "fullMean",
                "refMean",
                "gap",
                "cargoGap",
                "guideGap",
                "full_cargo",
                "ref_cargo",
                "full_hostage",
                "ref_hostage",
                "full_village",
                "ref_village",
                "full_dead",
                "ref_dead",
                "full_unknown",
                "ref_unknown",
                "full_selfSafe",
                "ref_selfSafe",
                "full_othersSafe",
                "ref_othersSafe",
                "full_second",
                "ref_second",
                "full_granted",
                "ref_granted",
                "full_hauls",
                "ref_hauls",
            ]
        }
        if x["method"] == "standard":
            arm["bounds"] = {
                k: float(Fraction(x[k]))
                for k in (
                    "observedLow",
                    "observedHigh",
                    "flagLow",
                    "flagHigh",
                    "low",
                    "high",
                )
            }
    for x in report.load_table("roads"):
        arm = result["/".join(x[k] for k in ("source", "level", "grid"))]
        arm["road"][x["road"]] = [int(x["n"]), float(Fraction(x["share"]))]
    for x in report.load_table("exposure"):
        arm = result["/".join(x[k] for k in ("source", "level", "grid"))]
        d = arm["pending"].setdefault(x["kind"], [0, 0])
        d[int(x["side"] == "ref")] += float(Fraction(x["wide"]))
    for x in report.load_table("strategy"):
        if x["panel"] != "all":
            continue
        arm = result["fresh/1/" + x["grid"]]
        arm["strategy" if x["alternative"] == "hold" else "adaptive"] = {
            k: float(Fraction(x[k]))
            for k in [
                "hold_deferred",
                "spendGap",
                "holdGap",
                "delta",
                "pairedChange",
                "otherChange",
                "sameVictory",
                "changeDuty",
                "newLoss",
                "newWin",
                "spend_cargo",
                "hold_cargo",
                "spend_hostage",
                "hold_hostage",
            ]
        }
    require(len(result) == 8, "missing display")
    for key, v in result.items():
        total = v["scenarios"]["standard"]["gap"]
        require(
            len(v["scenarios"]) == 5
            and sum(a[0] for a in v["road"].values()) == 512
            and abs(total - sum(a[1] for a in v["road"].values())) < 1e-8
            and (
                not key.startswith("fresh/1/")
                or abs(v["strategy"]["spendGap"] - total) < 1e-8
            ),
            "different populations",
        )
    return {"primary": header["primary"], "conditions": result}


def render():
    text = TEMPLATE.read_text()
    require(text.count("@@DATA@@") == 1, "template data")
    return text.replace(
        "@@DATA@@", json.dumps(model(), separators=(",", ":"), allow_nan=False)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale 1A panel")
