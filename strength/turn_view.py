"""Build a self-contained comparison. No ranking coordinates are read or written."""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from .adventure import turn_impact as impact
from .adventure import turn_population_report as whole
from .adventure import turn_report as record
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/turns.html"
TEMPLATE = ROOT / "strength/weight-preview/turns.html"


def model(folder=record.PUBLIC, matched=whole.PUBLIC):
    meta = record.verified(folder)
    main = whole.verified(matched)
    impact.verified()
    data = {"grid": main["primary"], "focusedGrid": meta["primary"], "party": {}}
    for row in whole.rows("totals", matched):
        name = "/".join(row[k] for k in ("level", "grid", "part", "mode", "side"))
        require(name not in data["party"], "duplicate party")
        data["party"][name] = {
            k: float(F(row[k]))
            for k in [
                "n",
                "average",
                "offer",
                "saved",
                "eventual",
                "attack",
                "cargo",
                "hostage",
                "openHostage",
                "safe",
                "dead",
                "unknown",
                "tries",
                "breach",
            ]
        }
    require(len(data["party"]) == 96, "missing group")

    data["omit"] = {
        "/".join(x[k] for k in ("level", "grid", "part", "test")): {
            k: float(F(x[k])) for k in ("different", "low", "high")
        }
        for x in record.captive_report.data(impact.PUBLIC / "influence.csv")
    }
    require(len(data["omit"]) == 48, "missing influence rows")

    def collect(label, keys, values, n):
        table = {}
        for x in record.rows(label, folder):
            address = "/".join(x[t] for t in keys.split())
            require(address not in table, "duplicate row")
            table[address] = {t: float(F(x[t])) for t in values.split()}
        require(len(table) == n, "missing condition")
        data[label] = table

    for day, main in (("1A", "hostage"), ("1B", "gift"), ("2A", "kept")):
        entries = {}
        for x in record.rows(day + "-effects", folder):
            if x["subset"] == "others":
                continue
            idx = "/".join([x["site"], x["part"], x["subset"]])
            require(idx not in entries, "ambiguous comparison")
            want = "n timely saved eventual natural again noTurn tied attack dash aid heal crystal dodge douse rescue disengage other unspent gain loss"
            detail = {key: float(F(x[key])) for key in want.split()}
            detail["delivery"] = float(F(x["delta_" + main]))
            entries[idx] = detail
        data[day] = entries
    collect(
        "1A-overview",
        "grid part arm",
        "n safe dead unknown hostage emergency words openHostage guideDead denFirst denCleric",
        len(record.road.ROUTES) * 6,
    )
    collect(
        "1A-rooms",
        "grid part arm area",
        "miss before n",
        len(record.road.ROUTES) * 6 * len(record.road.PLACES),
    )
    for day, columns, n in (
        ("1B", "gift score delivery unresolvedGift", 120),
        ("2A", "arrived kept message residentAlive gap", 48),
    ):
        collect(
            day + "-total",
            "site part role action",
            "n safe dead unknown charges " + columns,
            n,
        )
    return data


def render(folder=record.PUBLIC, matched=whole.PUBLIC):
    source = TEMPLATE.read_text()
    require(source.count("@@TURNS@@") == 1, "wrong template")
    return source.replace(
        "@@TURNS@@",
        json.dumps(
            model(folder, matched),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(render(*[Path(s) for s in sys.argv[2:]]))
    else:
        require(PAGE.read_bytes() == render(), "refresh turn comparison")
