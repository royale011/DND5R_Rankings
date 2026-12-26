"""A small offline view of matched groups. No weights or interpolated settings."""

import json
import sys
from pathlib import Path

from .adventure import lip_results
from .adventure import shaft_results as data
from .adventure.chain_catalog import require
from .storage import ROOT

TEMPLATE = ROOT / "strength/weight-preview/shaft.html"
PAGE = ROOT / "docs/weight-preview/shaft.html"


def model():
    meta = data.public()

    def collect(name, attrs, columns, allowed):
        result = {}
        for row in data.old.read(data.PUBLIC / (name + ".csv")):
            if not allowed(row):
                continue
            k = "/".join(row[x] for x in attrs.split())
            require(k not in result, "duplicate panel")
            result[k] = {v: int(row[v]) for v in columns.split()}
        return result

    placement = lip_results.public()
    landing = collect(
        "landing",
        "grid level part side landing",
        "n joint second last second_delivered last_delivered second_dead last_dead second_seatDead last_seatDead second_other last_other",
        lambda r: True,
    )
    threshold = collect("threshold", "grid level threshold side", "answered delivered", lambda r: True)
    require(len(landing) == 120 and len(threshold) == 36, "incomplete controls")
    display = set(data.PAIR) - {"captives"}

    def active(row):
        return row["group"] in display

    pair = collect(
        "paired",
        "grid level part group",
        "n deliveredFull deliveredRef deliveredNet bothTerms termsBothFull termsBothRef termsBothNet both contactFull contactRef contactNet gain loss low high",
        active,
    )
    stages = collect(
        "summary",
        "grid level part group side",
        "terms assembled enter proof returned delivered hearing lit downAbove deadAbove aboveWon stuck liveOpen",
        active,
    )
    order = collect(
        "order",
        "grid level part scenario side",
        "swapped joint "
        + " ".join(
            k + "_" + post
            for k in ("acted", "mainDash", "exposed", "fellInFight", "seatDead", "delivered")
            for post in ("second", "last")
        ),
        lambda r: True,
    )
    spells = collect(
        "reactions",
        "grid level group",
        "shield shieldEarly feather deliveredBefore deliveredNow",
        lambda r: r["group"] in ("cave", "self", "combined", "shelf"),
    )
    armor = collect("armor", "grid level group", "casts delivered", lambda r: r["part"] == "all")
    require(
        [len(t) for t in (pair, stages, order, spells, armor)] == [168, 336, 48, 16, 12], "missing comparison"
    )
    for k, p in pair.items():
        for kind, n in (("delivered", "n"), ("termsBoth", "bothTerms"), ("contact", "both")):
            a, b = p[kind + "Full"], p[kind + "Ref"]
            require(a - b == p[kind + "Net"] and 0 <= a <= p[n] and 0 <= b <= p[n], "invalid paired count")
        require(
            p["gain"] - p["loss"] == p["deliveredNet"] and p["low"] <= p["deliveredNet"] <= p["high"],
            "mixed endpoints",
        )
        for side, title in (("full", "Full"), ("ref", "Ref")):
            require(stages[k + "/" + side]["delivered"] == p["delivered" + title], "different totals")
    return {
        "main": "alternating" if "alternating" in (meta["primary"], placement["primary"]) else "square",
        "landing": landing,
        "threshold": threshold,
        "pair": pair,
        "stages": stages,
        "order": order,
        "spells": spells,
        "armor": armor,
    }


def render():
    s = TEMPLATE.read_text()
    require(s.count("@@DATA@@") == 1, "missing injection point")
    return s.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "regenerate shaft page")
