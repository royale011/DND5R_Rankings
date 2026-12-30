"""An offline comparison of the observation line and the separate V13 replay."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .adventure import gala_report as gem
from .adventure import outrun_report as edge
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/outrun.html"
PAGE = ROOT / "docs/weight-preview/outrun.html"


def values():
    gallery = defaultdict(Counter)
    catch = defaultdict(Counter)
    cases = {}
    for row in data(gem.PUBLIC / "by-opening.csv"):
        tag = "/".join(row[f] for f in ("mode", "plan", "arm"))
        gallery[tag].update(
            {
                k: int(v)
                for k, v in row.items()
                if k not in ("mode", "plan", "seed", "arm")
            }
        )
    for a in gallery.values():
        require(
            a["starts"] == 1024
            and a["free"] <= a["delivery"] <= a["through"] <= a["took"] <= a["starts"],
            "wrong denominator",
        )
    for r in data(edge.PUBLIC / "line.csv.gz"):
        if r["previous"] != "street-contact" or r["variant"] != "relief":
            continue
        if (
            r["mode"] == "square"
            and r["plan"] == "grasp"
            and r["decision"] == "aid"
            and (r["seed"], r["repeat"]) in (("30122311", "88"), ("30122312", "102"))
        ):
            cases[r["repeat"] + "/" + r["finish"]] = {
                k: int(r[k])
                for k in (
                    "pace",
                    "gap",
                    "thrown",
                    "maximum",
                    "spare",
                    "extra",
                    "runnerLevel",
                    "guardLevel",
                )
            }
        tag = "/".join(r[f] for f in ("mode", "plan", "decision", "finish"))
        d = catch[tag]
        d["total"] += 1
        d[r["ability"]] += 1
        d["steady"] += int(r["secure"])
        d["far"] += int(r["shielded"])
        d["grabs"] += int(r["grab"])
        d["extra"] += int(r["additional"])
        d["changed"] += int(r["extra"]) > 0
    require(len(cases) == 6, "missing examples")
    return {"cases": cases, "catch": catch, "gallery": gallery}


def render(source=SOURCE):
    page = source.read_text()
    require(page.count("@@ROOM@@") == 1, "broken comparison")
    return page.replace(
        "@@ROOM@@", json.dumps(values(), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale comparison")
    else:
        Path(sys.argv[1]).write_bytes(render())
