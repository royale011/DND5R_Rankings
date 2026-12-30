"""Offline matched trials. Keep cohort-specific outcomes separate from ranking weights."""

import json
import sys
from pathlib import Path

from .adventure import lane_directions, lane_results
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/lane.html"
PAGE = ROOT / "docs/weight-preview/lane.html"


def model():
    scope = lane_directions.public()

    def collect(name, key, columns):
        table = {}
        for row in lane_results.initial.old.read(lane_results.PUBLIC / (name + ".csv")):
            code = "/".join(row[k] for k in key.split())
            require(code not in table, "duplicate panel")
            table[code] = {k: int(row[k]) for k in columns.split()}
        return table

    first = collect(
        "summary", "grid level part tag side", "n delivered liveOpen involved help rival strikes dead"
    )
    pairs = collect("paired", "grid level part tag", "gain loss deliveredNet low high common")
    for code, pair in pairs.items():
        x, y = [first[code + "/" + s] for s in ("full", "ref")]
        require(
            pair["gain"] - pair["loss"] == pair["deliveredNet"] == x["delivered"] - y["delivered"],
            "different opening",
        )
    teams = collect(
        "teams", "grid day part arm role", "n task patrol arrived mouth safe dead open shared changedPosition"
    )
    net = collect("margins", "grid day part arm", "gain loss taskNet safeNet")
    for code, pair in net.items():
        x, y = [teams[code + "/" + s] for s in ("Wizard", "Ref")]
        require(
            pair["taskNet"] == x["task"] - y["task"] == pair["gain"] - pair["loss"]
            and pair["safeNet"] == x["safe"] - y["safe"],
            "different trios",
        )
    streets = "n againstPartyA againstPartyB clearChange changed resolvedA resolvedB withdrawB"
    return {
        "primary": scope["primary"],
        "first": first,
        "pairs": pairs,
        "teams": teams,
        "net": net,
        "town": collect("town", "site grid", streets),
        "mounted": collect("rider", "site grid", streets),
        "dragon": collect("dragon", "grid side arm", "n fight stepped cleared vane unknown slain struck"),
        "high": collect(
            "higher",
            "grid site who",
            "n opportunity prior0 prior1 prior2 after0 after1 after2 after1Open after2Open",
        ),
    }


def render():
    base = TEMPLATE.read_text()
    require(base.count("@@MODEL@@") == 1, "missing model")
    return base.replace("@@MODEL@@", json.dumps(model(), separators=(",", ":"), allow_nan=False)).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild lane preview")
