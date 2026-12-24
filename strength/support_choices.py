"""Offline, source-derived conditional comparisons; no rating or ranking output."""

import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.support_report import PUBLIC
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/support.html"
PAGE = ROOT / "docs/weight-preview/support.html"


def reduce_table(rows, index, keys, average=False):
    groups = defaultdict(list)
    for row in rows:
        groups["/".join(row[k] for k in index)].append(row)
    result = {}
    for k, g in groups.items():
        values = [sum(Fraction(x[label]) for x in g) for label in keys]
        result[k] = dict(
            n=len(g),
            **dict(
                zip(
                    keys,
                    (
                        round(100 * float(a / len(g)), 2) if average else int(a)
                        for a in values
                    ),
                    strict=True,
                )
            ),
        )
    return result


def values(root=PUBLIC):
    table = lambda stem: data(root / (stem + ".csv"))
    p = reduce_table(
        table("paired"),
        ["mode", "plan"],
        [
            "pairs",
            "entries",
            "old",
            "kept",
            "new",
            "now",
            "challenge",
            "recovered",
            "lateGift",
            "retry",
        ],
    )
    for r in p.values():
        require(
            r["pairs"] == 1024
            and r["n"] == 8
            and r["now"] == r["kept"] + r["new"]
            and r["recovered"] <= r["challenge"],
            "invalid pairs",
        )
    choices = reduce_table(
        table("responses"),
        ["mode", "plan", "case"],
        ["contacts", "edge", "held", "double", "knockout", "guardTook"],
    )
    for key, r in choices.items():
        require(
            r["contacts"]
            == sum(r[k] for k in ("edge", "held", "double", "knockout", "guardTook"))
            and r["n"] == 1,
            "edge coverage",
        )
        if key.endswith("/working"):
            require(r["edge"] == p[key.rsplit("/", 1)[0]]["now"], "wrong endpoint")
    k = reduce_table(
        [r for r in table("kennel") if r["mode"] == "square"],
        ["attitude", "modeOfHelp"],
        ["alone", "early", "late"],
        True,
    )
    trip = reduce_table(
        table("journey"),
        ["mode", "side", "plan"],
        ["rested", "spent", "converted", "valid", "remaining", "returnGem"],
    )
    h = reduce_table(
        table("investigation"),
        ["plan"],
        ["casts", "droppedHex", "hides", "passed", "probe", "delivered"],
    )
    require(
        [len(t) for t in (p, k, trip, h)] == [4, 6, 32, 6]
        and all(
            all(r["n"] == limit for r in rows.values())
            for limit, rows in [(23, k), (64, trip), (16, h)]
        ),
        "missing sample",
    )
    return dict(heist=p, chase=choices, kennel=k, cove=trip, giants=h)


def render():
    s = SOURCE.read_text()
    require(s.count("@@SUPPORT@@") == 1, "template mismatch")
    return s.replace(
        "@@SUPPORT@@", json.dumps(values(), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale comparison")
    else:
        Path(sys.argv[1]).write_bytes(render())
