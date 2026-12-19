"""Single-file comparison of observed trail decisions. Never writes a rating."""

import argparse
import csv
import json
from itertools import product
from pathlib import Path

from .adventure.chain_catalog import require
from .adventure.live_pilot import sha
from .adventure.relief_road import trials
from .adventure.relief_road_report import RULES
from .storage import ROOT

DIR = ROOT / "docs/work-notes/relief-20261219"
PAGE = ROOT / "docs/weight-preview/relief.html"
TEMPLATE = Path(__file__).parent / "weight-preview/relief.html"
KEYS = (
    "n",
    "safe",
    "dead",
    "open",
    "personal",
    "others",
    "militia",
    "militiaDead",
    "militiaOpen",
    "joined",
    "roadTrip",
    "called",
    "carrierSelf",
    "dispatch",
    "costScroll",
    "costSlot",
    "improved",
    "worse",
    "intercepted",
    "patrolClear",
    "travelDeath",
    "saves",
)


def model(folder=DIR):
    info = json.loads((folder / "audit.json").read_bytes())
    source = folder / "road.csv"
    require(
        info["rankEligible"] is False
        and info["primary"] in ("square", "alternating")
        and sha(source.read_bytes()) == next(k for f, n, k in info["files"] if f == source.name),
        "unsigned readings",
    )
    readings = {}
    with source.open(encoding="utf-8-sig") as stream:
        for r in csv.DictReader(stream):
            name = "|".join(r[x] for x in ("identity", "rule", "sample", "mode"))
            v = {k: int(r[k]) for k in KEYS}
            n = v["n"]
            require(
                name not in readings
                and n == (7436 if r["identity"] == "13" else 572)
                and v["safe"] == v["personal"] + v["others"] == n * 4 - v["open"] - v["dead"]
                and v["militia"] == n * 3 - v["militiaDead"] - v["militiaOpen"]
                and v["costScroll"] + v["costSlot"] == v["roadTrip"]
                and v["joined"] <= v["dispatch"] <= n - v["roadTrip"],
                "dishonest denominator",
            )
            readings[name] = [v[k] for k in KEYS]
    require(
        set(readings)
        == {
            "|".join(k)
            for k in product(
                (*trials.study.CANDIDATES, "13"), RULES, ("old", "new"), ("square", "alternating")
            )
        },
        "partial selection",
    )
    return {"fields": KEYS, "primary": info["primary"], "rows": readings}


def render(folder=DIR):
    source = TEMPLATE.read_text()
    require(source.count("@@RELIEF@@") == 1, "missing chart")
    return source.replace(
        "@@RELIEF@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    data = render()
    if args.output:
        args.output.write_bytes(data)
    else:
        require(PAGE.read_bytes() == data, "regenerate trail viewer")
    print("verified", len(model()["rows"]))
