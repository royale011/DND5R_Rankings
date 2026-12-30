"""Standalone view of paired observations. The slider cannot change the ranking."""

import json
import sys
from pathlib import Path

from .adventure import priority_driver_report as driver
from .adventure import priority_report as report
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/priorities.html"
TEMPLATE = ROOT / "strength/weight-preview/priorities.html"


def model(folder=report.PUBLIC):
    meta = report.public(folder)
    groups = {}
    for name in ("points", "teams", "sensitivity"):
        for x in report.read(folder / (name + ".csv")):
            k = "/".join(x.pop(i) for i in ("source", "level", "grid", "part"))
            entry = groups.setdefault(k, {})
            field = x.pop("model", "stress")
            if "side" in x:
                field += "/" + x.pop("side")
            require(field not in entry, "duplicate view")
            entry[field] = {i: float(v) for i, v in x.items() if v}
    require(len(groups) == 24 and all(len(v) == 11 for v in groups.values()), "missing comparison")
    driver.public(folder)
    shipments = {}
    for r in report.read(folder / "driver.csv"):
        source = r["source"]
        _, second = report.a.runs.BLOCKS[source]
        part = "second" if int(r["seed"]) >= second else "first"
        for block in ("all", part):
            key = "/".join((source, "1", r["grid"], block))
            vals = shipments.setdefault(key, {}).setdefault(r["side"], [0, 0, 0, 0])
            vals[0] += 1
            if int(r["roadWon"]):
                vals[1] += 1
                vals[2] += int(r["pursuitH6"]) < int(r["receipt"])
                vals[3] += int(r["pursuitActor"]) or int(r["pursuitTarget"])
    require(
        len(shipments) == 12
        and all(
            set(item) == {"full", "ref"}
            and all(n == groups[k]["stress"]["n"] and a == b for n, a, b, _ in item.values())
            for k, item in shipments.items()
        ),
        "missing driver evidence",
    )
    return {"primary": meta["primary"], "groups": groups, "shipments": shipments}


def render():
    source = TEMPLATE.read_text()
    require(source.count("@@DATA@@") == 1, "changed template")
    return source.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild priorities page")
