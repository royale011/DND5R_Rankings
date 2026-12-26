"""Generate the local 1A return panel from the public checked rows."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import town_report as report
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/town.html"
TEMPLATE = ROOT / "strength/weight-preview/town.html"


def model():
    meta = report.public()
    index = {}

    def add(k, keys, fields, all_panels=False):
        result = {}
        for row in report.rows(k):
            if not all_panels and row["panel"] != "all":
                continue
            name = "/".join(row[f] for f in keys)
            require(name not in result, "duplicate key")
            result[name] = {
                f: float(F(row[f])) if row[f] != "" else None for f in fields
            }
        index[k] = result

    add(
        "summary",
        ("level", "grid", "order", "loss"),
        (
            "n",
            "full",
            "ref",
            "net",
            "retreat",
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
            "low",
            "high",
        ),
    )
    add(
        "recovery",
        ("level", "grid", "side", "camp", "arm"),
        (
            "n",
            "paid",
            "wentBack",
            "priceCp",
            "noLight",
            "trapped",
            "noTool",
            "post",
            "west",
            "hostage",
            "village",
            "dead",
            "unknown",
        ),
    )
    add(
        "corrections",
        ("level", "grid", "order"),
        ("before", "after", "refChange", "diff", "role"),
    )
    add(
        "shelter",
        ("level", "grid", "side", "action"),
        (
            "n",
            "pause",
            "wizardGain",
            "laterGain",
            "hpGain",
            "den",
            "hostage",
            "village",
            "dead",
            "unknown",
        ),
    )
    for v in index["summary"].values():
        require(
            v["n"] == 512 and abs(v["full"] - v["ref"] - v["net"]) < 1e-8,
            "wrong denominator",
        )
        for side in ("full", "ref"):
            require(
                sum(v[side + "_" + what] for what in ("village", "dead", "unknown"))
                == 2048,
                "missing crew",
            )
    require(
        len(index["summary"]) == 4 * len(report.table.SCENES)
        and len(index["recovery"]) == 96
        and len(index["corrections"]) == 28
        and len(index["shelter"]) == 24,
        "missing panels",
    )
    return {"primary": meta["primary"], **index}


def render():
    html = TEMPLATE.read_text()
    require(html.count("@@TOWN@@") == 1, "bad payload")
    return html.replace(
        "@@TOWN@@",
        json.dumps(model(), ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale town panel")
