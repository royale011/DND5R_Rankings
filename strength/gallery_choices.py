"""Only display the observed paid forks for the museum staff experiments."""

import json
import sys
from pathlib import Path

from .adventure import artwing_report as report
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/gallery.html"
PAGE = ROOT / "docs/weight-preview/gallery.html"


def payload(folder=report.PUBLIC):
    rows = {}
    for item in data(folder / "counts.csv"):
        if item["case"] != "all" and item["arm"] != "all":
            continue
        if item["arm"] not in ("all", "base-kit", "skip-kit"):
            continue
        k = "/".join(item[i] for i in ("mode", "set", "case", "arm"))
        require(k not in rows, "duplicate")
        row = {
            f: int(item[f])
            for f in (
                "n",
                "answered",
                "launch",
                "delivery",
                "stalls",
                "called",
                "arrived",
                "safe",
            )
        }
        require(
            row["n"] >= row["launch"] >= row["delivery"] >= row["safe"] >= 0,
            "wrong delivery",
        )
        rows[k] = row
    for mode in ("square", "alternating"):
        require(
            rows[mode + "/die/all/all"]["answered"] * 8
            == rows[mode + "/reroll/all/all"]["n"],
            "different denominator",
        )
        require(
            rows[mode + "/bard/all/base-kit"] == rows[mode + "/appeal/all/skip-kit"],
            "different role",
        )
    for t in data(folder.parent / "gala-return-20261225/counts.csv"):
        if t["arm"] != "all":
            continue
        k = "/".join((t["grid"], "keep", t["case"], t["look"], t["custody"]))
        require(k not in rows, "duplicate return")
        rows[k] = {
            name: int(t[name])
            for name in (
                "n",
                "ready",
                "oldHand",
                "delivery",
                "gained",
                "lost",
                "stall",
                "closing",
                "deposit",
                "leave",
                "statusOpen",
                "free",
            )
        }
    for t in data(folder.parent / "gala-choices-20261225/branches.csv"):
        if t["arm"] != "all":
            continue
        k = "/".join((t["grid"], "late", t["case"], t["gift"]))
        require(k not in rows, "duplicate interception")
        rows[k] = {
            name: int(t[name])
            for name in (
                "n",
                "handoff",
                "clear",
                "fromShout",
                "whenShout",
                "partial",
                "used",
                "sameSecond",
            )
        }
    for mode in ("square", "alternating"):
        for condition in ("inside", "interrupt", "north", "bad-tip", "all"):
            group = rows[mode + "/appeal/" + condition + "/all"]
            against = rows[mode + "/keep/" + condition + "/0/accept"]
            require(
                group["n"] == against["n"] and group["delivery"] == against["oldHand"],
                "wrong match",
            )
            repeats = [
                rows[mode + "/late/" + condition + "/" + x] for x in ("grasp", "none")
            ]
            require(
                sum(x["n"] for x in repeats) == group["n"] * 8
                and sum(x["fromShout"] for x in repeats) == group["called"] * 8,
                "wrong repetition",
            )
    return rows


def diversions(folder):
    base = folder.parent / "stalls-20261226"
    result = {}
    clocks = data(base / "clocks.csv")
    attempts = data(base / "approach.csv")
    for mode in ("square", "alternating"):
        options = {}
        for plan in ("timed", "crowd", "minute"):
            for early in ("0", "1"):
                part = [
                    v
                    for v in clocks
                    if v["grid"] == mode
                    and v["plan"] == plan
                    and v["early"] == early
                    and v["exchange"] == "1"
                ]
                whole = [v for v in part if v["watch"] == "close"]
                deny = [v for v in part if v["source"] == "visible armor"]
                require(
                    len(whole) == 2
                    and sum(int(v["n"]) for v in whole) == 448
                    and len(deny) == 1
                    and int(deny[0]["n"]) == 64,
                    "incomplete museum arrival",
                )
                options[plan + early] = [
                    *(
                        sum(int(v[k]) for v in whole)
                        for k in ("stall", "armor", "pending")
                    ),
                    int(deny[0]["left"]),
                ]
        outcomes = {
            v["arm"]: [int(v[k]) for k in ("n", "contact", "handed", "free")]
            for v in attempts
            if v["grid"] == mode
        }
        require(
            len(outcomes) == 8
            and outcomes["all"][0] == 3584
            and all(0 <= d <= c <= b <= a for a, b, c, d in outcomes.values()),
            "incomplete diversion",
        )
        result[mode] = {"clocks": options, "outcomes": outcomes}
    return result


def render(folder=report.PUBLIC, source=SOURCE):
    text = source.read_text()
    require(text.count("@@GUEST@@") == 1, "missing data")
    require(text.count("@@DIVERSION@@") == 1, "missing clock")
    text = text.replace(
        "@@DIVERSION@@",
        json.dumps(diversions(folder), sort_keys=True, separators=(",", ":")),
    )
    return text.replace(
        "@@GUEST@@", json.dumps(payload(folder), separators=(",", ":"), sort_keys=True)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale page")
