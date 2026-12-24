"""Offline, paired comparisons. Only actual combinations, no blended ranks."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.rejoin_report import PUBLIC
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/rejoin.html"
SOURCE = ROOT / "strength/weight-preview/rejoin.html"


def values(folder=PUBLIC):
    seen = {}
    for r in data(folder / "summary.csv"):
        if r["plan"].endswith("-raw"):
            continue
        key = "/".join(r[k] for k in ("mode", "part", "plan"))
        require(
            key not in seen and int(r["delta"]) == int(r["gain"]) - int(r["loss"]),
            "mismatched pairs",
        )
        seen[key] = {
            k: int(v) for k, v in r.items() if k not in ("mode", "part", "plan", "ref")
        } | {"ref": r["ref"]}
    table = {}
    for r in data(folder / "table-net.csv"):
        k = r["mode"] + "/" + r["removed"]
        require(
            k not in table and F(r["party"]) - F(r["substitute"]) == F(r["delta"]),
            "overlapping seat",
        )
        table[k] = {
            a: float(F(r[a])) for a in ("party", "substitute", "delta", "eligible")
        }
    workers = Counter()
    for r in data(folder / "staff.csv"):
        require(r["delivery"] == "", "new award")
        workers[r["window"]] += int(r["n"])
    require(
        len(seen) == 80 and len(table) == 20 and sum(workers.values()) == 2016,
        "incomplete comparison",
    )
    pressure = {}
    for r in data(folder / "pressure.csv"):
        if r["subset"] != "stride":
            continue
        key = r["mode"] + "/" + r["plan"]
        require(
            key not in pressure
            and int(r["n"]) == 32
            and int(r["added"]) - int(r["lost"]) == int(r["confirmed"]) - int(r["old"]),
            "unmatched consult",
        )
        pressure[key] = {
            k: int(r[k])
            for k in ("n", "added", "lost", "priorDead", "dead", "confirmed", "old")
        }
    require(len(pressure) == 10, "incomplete payments")
    return {"game": seen, "rite": table, "staff": dict(workers), "pressure": pressure}


def render(source=SOURCE, folder=PUBLIC):
    html = source.read_text()
    require(html.count("@@REJOIN@@") == 1, "missing data tag")
    return html.replace(
        "@@REJOIN@@", json.dumps(values(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale preview")
    else:
        Path(sys.argv[1]).write_bytes(render())
