"""Render only previously verified room controls, with no ranking or weight edits."""

import json
import sys
from pathlib import Path

from .adventure import museum_signal_report as evidence
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/signal.html"
PAGE = ROOT / "docs/weight-preview/signal.html"


def render(folder=evidence.PUBLIC):
    series = {}
    for row in data(folder / "comparisons.csv"):
        if row["part"] not in ("all", "A", "B"):
            continue
        if row["scene"] not in (
            "original",
            "original-pause",
            "reassigned",
            "reassigned-pause",
            "window",
        ):
            continue
        if row["scene"] != "window" and (
            row["mode"] != "square"
            or row["rule"]
            not in ("silent", "muffled", "chase", "words", "combined", "cordon")
        ):
            continue
        key = "|".join(row[n] for n in ("scene", "rule", "part", "mode"))
        require(key not in series, "duplicate display")
        series[key] = {
            k: int(row[k])
            for k in (
                "n",
                "entered",
                "word",
                "match",
                "seen",
                "early",
                "grab",
                "got",
                "clean",
                "door",
                "sill",
                "pulled",
                "stillHeld",
            )
        }
    text = SOURCE.read_text()
    require(len(series) == 102 and text.count("@@ROOM@@") == 1, "missing cells")
    return text.replace(
        "@@ROOM@@", json.dumps(series, sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    evidence.verify()
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "stale room page")
    else:
        Path(sys.argv[1]).write_bytes(render())
