"""Expose only replayed selections for the court, including a trace of one failed counter."""

import json
import lzma
import sys
from pathlib import Path

from .adventure import cloud_report as report
from .adventure import grid_policy
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.cloud_check import selected
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/cloud.html"
PAGE = ROOT / "docs/weight-preview/cloud.html"


def frames(v):
    rows = selected(v, "sight")[:3]
    require(
        [e["name"] for e in rows] == ["Cloudkill", "Fireball", "Scorching Ray"]
        and rows[1]["memory"]
        and rows[1]["available"] == ["wizard"]
        and not rows[1]["observers"]
        and rows[2]["at"] == rows[0]["at"] + 6
        and "warlock" in rows[2]["observers"],
        "unmatched story",
    )
    responses = [
        (e["token"], e["hero"], e["interrupted"])
        for e in v["contest"]
        if e["kind"] == "proxy-answer"
    ]
    require(
        responses[:2] == [("proxy-1", "warlock", False), ("proxy-3", "warlock", False)],
        "different reaction",
    )
    return [
        {
            "centre": e["centre"],
            "pos": {
                k: e["positions"][g][:2]
                for k, g in {
                    "caster": e["host"],
                    "wight": "west-0",
                    "wizard": "wizard",
                    "cleric": "cleric",
                    "rogue": "rogue",
                    "warlock": "warlock",
                }.items()
            },
        }
        for e in rows
    ]


def payload(folder=report.PUBLIC):
    from .adventure import rejoin
    from .adventure.cloud_trial import cases
    from .adventure.validation import digest

    wanted = {
        digest(q): (q["lane"], q["origin"])
        for q in cases(rejoin.frozen())
        if q["feature"] == "plain" and q["retry"] == 26
    }
    moments = {}
    with lzma.open(folder / report.TAPE) as tape:
        for r in tape:
            name, key, v = json.loads(r)
            if name != "cloud":
                break
            if key in wanted:
                pair = wanted[key]
                feet = sum(
                    e["feet"]
                    for e in selected(v, "step")
                    if e["dir"] == 1 and e["at"] == 14436
                )
                moments[pair] = {"feet": feet, "scene": frames(v)}
            if len(moments) == 4:
                break
    stats = {
        (t["lane"], t["origin"], t["feature"], t["answer"], t["block"]): t
        for t in data(folder / "summary.csv")
    }
    follow = {
        (t["lane"], t["attack"], t["variant"]): t for t in data(folder / "follow.csv")
    }
    response = {
        (t["lane"], t["variant"], t["feature"]): t
        for t in data(folder / "abilities.csv")
        if t["batch"] == "all"
    }
    out = {}
    for mode in grid_policy.MODES:

        def take(row, n, fields):
            require(int(row["n"]) == n, "wrong group")
            return {k: int(row[k]) for k in fields.split()}

        z = {
            "traits": [
                take(stats[mode, "middle", f, "move", "all"], 32, "cloud full deaths")
                for f in ("plain", "diviner", "evoker", "fiend")
            ],
            "after": [
                take(follow[mode, a, r], 14, "full route call deaths")
                for r in ("fixed", "fresh")
                for a in ("fog", "fire")
            ],
        }
        for origin in ("middle", "east"):
            z[origin] = moments[mode, origin] | {
                "options": [
                    take(
                        stats[mode, origin, "plain", a, "formed"],
                        14,
                        "clear lost deaths full reserve dispel",
                    )
                    for a in ("move", "dispel", "hold", "wait")
                ]
            }
        for choice in ("fixed", "fresh"):
            z[choice] = [
                take(response[mode, choice, k], 14, "full deaths clear gained lostFull")
                for k in ("plain", "diviner", "evoker", "fiend")
            ]
        out[mode] = z
    return out


def render(folder=report.PUBLIC, source=SOURCE):
    text = source.read_text()
    require(text.count("@@FOG@@") == 1, "missing slot")
    return text.replace(
        "@@FOG@@", json.dumps(payload(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(render() == PAGE.read_bytes(), "rebuild court replay")
