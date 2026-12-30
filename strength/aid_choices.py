"""One local preview for early requests, later interventions and the separate street study."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import care_request_report as data
from .adventure import long_road_report as road
from .adventure.captive_report import data as read_table
from .adventure.chain_catalog import require

TEMPLATE = ROOT / "strength/weight-preview/aid-choices.html"
PAGE = ROOT / "docs/weight-preview/aid-choices.html"


def join(rows, by, keys):
    result = {}
    for r in rows:
        name = "|".join(r[k] for k in by.split())
        require(name not in result, "duplicate group")
        result[name] = {k: float(F(r[k])) for k in keys.split()}
    return result


def model():
    h = road.verify()
    return {
        "primary": h["primary"],
        "den": join(
            data.rows("totals"),
            "level grid part side trial",
            "n eligible ask issued used fed ready acted interrupted average safe dead unknown selfSafe othersSafe cargo hostage openHostage",
        ),
        "later": join(
            (r for r in data.rows("later") if r["reason"] == "missing"),
            "visit trial",
            "n meeting ask permission issued committed fight used fed ready safe newDead unknown hostage share unused",
        ),
        "town": join(
            data.rows("streets"),
            "grid part side trial",
            "n cast kept escaped stillOpen arrived residentAlive residentDeaths gap safe dead unknown giantHeld giantSkips shakes lostConcentration broken wizardHit hits damage",
        ),
        "road": join(
            read_table(road.PUBLIC / "totals.csv"),
            "grid part side trial",
            "n arrived alive afterDeath afterDamage moved escapedSouth residentAlive residentDeaths kept safe dead unknown",
        ),
    }


def render():
    template = TEMPLATE.read_text()
    require(template.count("@@DATA@@") == 1, "missing data")
    return template.replace(
        "@@DATA@@",
        json.dumps(model(), ensure_ascii=False, allow_nan=False, separators=(",", ":")),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "refresh aid-choices.html")
    else:
        Path(sys.argv[1]).write_bytes(render())
