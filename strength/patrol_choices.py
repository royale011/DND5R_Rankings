"""Offline comparisons of the registered trials. No in-browser simulation."""

import json
import sys
from pathlib import Path

from .adventure import roving_report as evidence
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/patrol.html"
PAGE = ROOT / "docs/weight-preview/patrol.html"


def bundle(folder=evidence.PUBLIC):
    vault = {}
    for r in data(folder / "pairs.csv"):
        k = "|".join(r[c] for c in ("garrison", "scope", "stage", "patrol"))
        require(k not in vault, "duplicate cell")
        vault[k] = {
            m: int(r[m])
            for m in (
                "n",
                "returns",
                "complete",
                "g31",
                "g33",
                "passage",
                "usages",
                "words",
                "fallen",
                "died",
                "incapable",
                "lost",
                "gained",
            )
        }
    grip = {
        i["carrier"] + "|" + i["guards"] + "|" + i["opportunity"]: [
            float(i[c]) for c in ("cleanLowPct", "cleanHighPct")
        ]
        for i in data(folder / "grip.csv")
    }
    chance = {}
    for r in data(folder / "overlap.csv"):
        if r["zone"] != "outpost":
            continue
        key = r["before"] + "-" + r["alert"] + "|" + str(int(bool(r["present"])))
        chance[key] = [
            [int(r[k]), r[k + "Nonempty"], r[k + "Expected"]]
            for k in ("vacant", "once", "each")
        ]
    require(
        len(vault) == 120 and len(grip) == 15 and len(chance) == 8,
        "display missing comparisons",
    )
    return dict(vault=vault, grip=grip, chance=chance)


def render(folder=evidence.PUBLIC):
    template = SOURCE.read_text()
    require(template.count("@@PATROL@@") == 1, "invalid template")
    return template.replace(
        "@@PATROL@@", json.dumps(bundle(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    evidence.verify()
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "stale patrol page")
    else:
        Path(sys.argv[1]).write_bytes(render())
