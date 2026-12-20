"""Offline condition picker. Only linked, signed records are available."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from .adventure import cordon_report as report
from .adventure.chain_catalog import require
from .adventure.sortie_results import rows
from .lifeline_view import labels
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/cordon.html"
UI = Path(__file__).parent / "weight-preview/cordon.html"
TEAM = (
    "n",
    "entered",
    "mass",
    "dead",
    "pillar",
    "escape",
    "suppress",
    "fifth",
    "later",
    "tried",
    "wizLeft",
    "lockLeft",
    "stopped",
    "allUp",
    "interrupted",
    "open",
    "low",
    "high",
    "deadScout",
    "lowSeat",
)
AID = ("met", "slots", "paid", "metNet")
LOG = (
    "mask",
    "dead",
    "interrupted",
    "tried",
    "wizLeft",
    "lockLeft",
    "stopped",
    "fifth",
    "later",
    "deadScout",
    "allUp",
    "pillarActions",
    "first",
    "entered",
)


def key(r):
    return r["identity"] + "@" + r["variant"]


def model(folder=report.PUBLIC):
    signed = report.public(folder)
    classes = labels()
    title = {"*": "全部参评路线"}
    tax = {}
    for r in rows(folder / "station.csv.gz"):
        tag = key(r)
        name, _, book = classes[r["identity"]]
        label = name.removesuffix("总评")
        if "/" in r["identity"] and not r["identity"].startswith("build:"):
            label += " · " + book
        if r["variant"] not in ("", "default"):
            label += " · " + r["variant"]
        title[tag] = label
        tag2 = "/".join(r[k] for k in ("mode", "rolls", "hours", "plan"))
        slot = tax.setdefault(tag2, {})
        require(tag not in slot, "duplicate decision")
        slot[tag] = [int(r[k]) / signed["clock"]["unit"] for k in AID]
    require(len(tax) == 68 and all(len(v) == 548 for v in tax.values()), "missing time choices")
    for values in tax.values():
        values["*"] = [sum(v[j] for k, v in values.items() if k != "Ref@") for j in range(len(AID))]
    groups = defaultdict(dict)
    for r in rows(folder / "teams.csv"):
        q = "/".join(r[k] for k in ("mode", "gate", "plan", "who"))
        ledger = groups[q]
        require(r["sample"] not in ledger, "duplicate sample")
        ledger[r["sample"]] = [int(r[k]) for k in TEAM]
    supplies = defaultdict(lambda: defaultdict(lambda: [0] * 4))
    for r in rows(folder / "resources.csv.gz"):
        q = "/".join(r[k] for k in ("mode", "gate", "plan", "who"))
        t = supplies[q][report.workshop.sample(int(r["seed"]))]
        t[0] += int(int(r["riteAt"]) >= 0)
        t[1] += int(r["method"] == "intervention")
        t[2] += int(r["method"] == "wish")
        t[3] += int(r["dice"])
    require(len(supplies) == 52, "unverified party resources")
    details = defaultdict(dict)
    for r in rows(folder / "cases.csv.gz"):
        if r["gate"] not in ("one", "now") or r["plan"] not in report.workshop.CONTROL:
            continue
        q = "/".join(r[k] for k in ("mode", "gate", "plan", "who"))
        details[q][r["seed"]] = [r[k] if k == "mask" else int(r[k]) for k in LOG]
    require(
        set(details) <= groups.keys() and all(len(v) == 128 for v in details.values()), "missing paired seeds"
    )
    require(len(groups) == 216 and len(details) == 104, "missing conditions")
    return {
        "team": groups,
        "supplies": supplies,
        "fields": TEAM,
        "log": details,
        "columns": LOG,
        "tax": tax,
        "title": title,
        "primary": signed["chamber"]["grid"]["primary"],
        "station": signed["stationGrid"]["selection"]["primary"],
    }


def render(folder=report.PUBLIC):
    template = UI.read_text()
    require(template.count("@@TABLES@@") == 1, "data tag")
    return template.replace(
        "@@TABLES@@",
        json.dumps(model(folder), ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    data = render()
    if a.output:
        a.output.write_bytes(data)
    else:
        require(PAGE.read_bytes() == data, "rebuild report")
    print(len(data))
