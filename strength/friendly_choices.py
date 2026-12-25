"""Render the local court comparison without calling a simulation from the browser."""

import json
import sys
from pathlib import Path

from .adventure import friendly_check, friendly_flank, friendly_grid
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.friendly_report import PUBLIC
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/friendly.html"
SOURCE = ROOT / "strength/weight-preview/friendly.html"
POINTS = {
    "spare": None,
    "risk": "area32",
    "flank": friendly_flank.POINT,
    "edge": "court-east-aim",
}


def shapes():
    people = {k: xy[:2] for k, xy in friendly_check.LINE.items()} | {
        "ally": [-5, 0],
        "caster": [-30, 0],
    }
    projections = {}
    for rule, name in POINTS.items():
        pt = friendly_flank.ORIGINS[name] if name else None
        inside = [k for k, t in people.items() if pt and friendly_grid.caught(pt, t)]
        squares = []
        if pt:
            for x in range(-35, 41, 5):
                for y in range(-40, 26, 5):
                    if friendly_grid.caught(pt, (x, y)):
                        squares.append([x, y])
        projections[rule] = {"centre": pt, "affected": inside, "squares": squares}
    return {"people": people, "shapes": projections}


def payload(folder=PUBLIC):
    stats = {}
    for r in data(folder / "summary.csv"):
        key = "/".join(r[x] for x in ("mode", "block", "rule", "feature"))
        require(key not in stats and r["rule"] in POINTS, "wrong conditions")
        stats[key] = {
            x: int(r[x])
            for x in [
                "n",
                "full",
                "route",
                "active",
                "deaths",
                "gain",
                "more",
                "less",
                "saved",
                "additional",
                "deathDelta",
                "wardDown",
                "risk",
                "ally",
                "allyDead",
                "firstLoss",
                "damageSaved",
                "earlier",
            ]
        }
    require(len(stats) == 96, "missing slice")
    for k, v in stats.items():
        ref = stats[k.rsplit("/", 1)[0] + "/plain"]
        require(
            0 <= v["full"] <= v["route"] <= v["n"] == ref["n"]
            and v["full"] - ref["full"] == v["gain"] == v["more"] - v["less"]
            and ref["deaths"] - v["deaths"]
            == v["deathDelta"]
            == v["saved"] - v["additional"],
            "different denominator",
        )
    return shapes() | {"stats": stats}


def render(source=SOURCE, folder=PUBLIC):
    template = source.read_text()
    require(template.count("@@COURT@@") == 1, "missing data area")
    return template.replace(
        "@@COURT@@", json.dumps(payload(folder), separators=(",", ":"), sort_keys=True)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "outdated court comparison")
