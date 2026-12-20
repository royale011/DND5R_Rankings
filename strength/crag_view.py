"""Render only measured 1A combinations, independent of the current rankings."""

import json
import sys
from pathlib import Path

from .adventure import crag_results as report
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/crag.html"
TEMPLATE = ROOT / "strength/weight-preview/crag.html"


def model():
    info = report.public()

    def collect(name, keys, columns):
        result = {}
        for row in report.read(report.PUBLIC / (name + ".csv")):
            if row.get("part", "all") != "all":
                continue
            index = "/".join(row[k] for k in keys.split())
            require(index not in result, "duplicate")
            result[index] = {c: int(row[c]) for c in columns.split()}
        return result

    summary = collect(
        "summary",
        "level grid group",
        "n answered eligible prior accepted repeat terms h7 warned h8 mouth returned delivered recovered previous same onlyEarly onlyOld unknownEarly unresolved liveOpen noSurvivor savedFromStop stoppedInstead deathInDelivery",
    )
    prices = collect("prices", "level grid group price", "n test agreed delivered")
    tactics = collect("choices", "level grid group plan", "hear delivered open liveOpen")
    require(
        len(summary) == 4 * len(report.sim.VARIANTS)
        and len(prices) == 4 * len(report.sim.PRICE_ARMS) * (1 + len(report.sim.PRICES))
        and len(tactics) == 96,
        "incomplete view",
    )
    for route in ("line", "line-scout", "line-alarm", "file", "together", "stairs"):
        require(route in report.sim.PRICE_ARMS, "missing payment branch in the selector")
    for k, s in summary.items():
        require(s["delivered"] <= s["returned"] <= s["h8"] <= s["terms"] <= s["n"] == 96, "bad denominator")
        if k + "/statue" in prices:
            require(prices[k + "/statue"]["delivered"] == s["delivered"], "different base payment")
    return {"main": info["primary"], "summary": summary, "prices": prices, "choices": tactics}


def render():
    template = TEMPLATE.read_text()
    require(template.count("@@DATA@@") == 1, "mismatched page")
    return template.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "regenerate the 1A comparison")
