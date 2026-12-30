"""Build a standalone comparison of known-route search and its uncertainty."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.reacquire_report import PUBLIC
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/reacquire.html"
PAGE = ROOT / "docs/weight-preview/reacquire.html"


def values(folder=PUBLIC):
    base = defaultdict(Counter)
    lengths = defaultdict(Counter)
    support = defaultdict(Counter)

    def key(r):
        return r["mode"] + "/" + r["plan"] + "/"

    for r in data(folder / "openings.csv"):
        k = key(r) + r["policy"]
        base[k].update(
            {
                f: int(z)
                for f, z in r.items()
                if f not in ("policy", "mode", "seed", "plan", "base")
            }
        )
        base[k]["b" + r["seed"][:2]] += int(r["free"])
    for r in data(folder / "corners.csv.gz"):
        k = key(r) + r["policy"]
        lengths[k][r["length"] + r["layout"]] += int(r["free"])
    for r in data(folder / "recovery.csv.gz"):
        if r["policy"] != "follow":
            continue
        k = key(r) + r["slot"] + "/" + r["order"]
        for seat in ("Wizard", "Ref"):
            support[k][seat + "move"] += int(r[seat + "drag"]) > 0
            support[k][seat + "ended"] += r[seat + "Both"] in ("guard-out", "concealed")
            support[k][seat + "held"] += r[seat + "Both"] == "caught"
            require(
                0 <= support[k][seat + "ended"] <= support[k][seat + "move"],
                "rescue exceeds contact",
            )
    for k, c in base.items():
        require(
            c["b29"] + c["b30"] == c["free"] <= c["deliveries"]
            and c["free"] + c["exposed"] + c["close"] + c["quit"] == c["deliveries"],
            "double counted fate",
        )
    return {"base": base, "lengths": lengths, "support": support}


def render(folder=PUBLIC, source=SOURCE):
    t = source.read_text()
    require(t.count("@@REPLAY@@") == 1, "bad comparison page")
    return t.replace(
        "@@REPLAY@@", json.dumps(values(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(render() == PAGE.read_bytes(), "stale view")
    else:
        Path(sys.argv[1]).write_bytes(render())
