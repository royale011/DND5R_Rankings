"""Offline comparison of paired local outcomes. No estimate of table frequency."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.sentinel_report import PUBLIC
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/connection.html"
SOURCE = ROOT / "strength/weight-preview/connection.html"
SIZES = {
    "information": 17,
    "rules": 8,
    "live": 32,
    "multiple": 14,
    "hazard": 32,
    "crew": 32,
}


def collect(folder=PUBLIC):
    groups = {}
    for row in data(folder / "summary.csv"):
        part = row["panel"]
        k = "/".join((row["mode"], part, row["plan"]))
        n = int(row["n"])
        require(
            k not in groups
            and n == SIZES[part]
            and 0 <= int(row["full"]) <= int(row["passed"]) <= n
            and int(row["answers"]) >= int(row["stopped"]) >= 0
            and int(row["mageLeft"]) + int(row["paidByMage"]) == n
            and int(row["pactLeft"]) + int(row["paidByPact"]) == 2 * n,
            "unmatched totals",
        )
        groups[k] = {
            f: int(row[f])
            for f in (
                "n",
                "full",
                "passed",
                "dead",
                "answers",
                "stopped",
                "alerted",
                "ward",
                "darts",
                "mageLeft",
                "pactLeft",
                "fireballs",
                "requests",
            )
        }
    require(len(groups) == 54, "missing panel")
    gates = {}
    for row in data(folder / "gates.csv"):
        hp = int(row["startHp"])
        key = f"{hp}/{row['upcast']}"
        entry = [float(Fraction(row[f])) for f in ("success", "down", "reconsider")]
        require(
            abs(sum(entry) - 1) < 1e-12 and gates.setdefault(key, entry) == entry,
            "wrong odds",
        )
    require(len(gates) == 10, "missing survivor")
    return {"plans": groups, "gates": gates}


def render(source=SOURCE, folder=PUBLIC):
    text = source.read_text()
    require(text.count("@@CONNECTION@@") == 1, "invalid template")
    return text.replace(
        "@@CONNECTION@@",
        json.dumps(collect(folder), sort_keys=True, separators=(",", ":")),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale explorer")
