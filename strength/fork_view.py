"""Offline reading page with the same verified fractions as the paired report."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from strength.storage import ROOT

from .adventure import fork_report as source
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/fork.html"
TEMPLATE = ROOT / "strength/weight-preview/fork.html"


def model(home=source.PUBLIC):
    meta = source.public(home)
    keys = ["n", "gap", "freight", "rescue", "lower", "upper", "fullScore", "refScore"]
    keys.extend(
        f"{s}_{k}"
        for s in ("full", "ref")
        for k in (
            "cargo",
            "hostage",
            "village",
            "deaths",
            "unknown",
            "subject",
            "partners",
            "all",
            "together",
            "den",
            "chief",
            "camp",
            "alone",
            "slot",
            "dice",
        )
    )

    def pack(name, index):
        items = {}
        for r in source.read(home / (name + ".csv")):
            if r.get("die", "mean") != "mean":
                continue
            idx = "/".join(r[k] for k in index)
            require(idx not in items, "duplicate selection")
            items[idx] = [float(Fraction(r[k])) for k in keys]
        return items

    panels = {}
    for name in ("summary", "paired"):
        panels[name] = pack(name, ("level", "grid", "case", "policy", "condition"))
        require(len(panels[name]) == 64, "incomplete days")
    panels["care"] = pack("intervention", ("level", "grid", "control"))
    require(len(panels["care"]) == 32, "incomplete stop")
    watch = {}
    for row in source.read(home / "watch.csv"):
        key = "/".join(row[n] for n in ("level", "grid", "plan"))
        require(key not in watch, "duplicate patrol")
        watch[key] = {
            name: float(Fraction(row[name]))
            for name in (
                "gap",
                "old_gap",
                "full_hostage",
                "old_full_hostage",
                "ref_hostage",
                "old_ref_hostage",
            )
        }
    require(len(watch) == 8, "missing patrol")
    panels["watch"] = watch
    return dict(primary=meta["primary"], keys=keys, **panels)


def render():
    html = TEMPLATE.read_text()
    require(html.count("@@DATA@@") == 1, "changed template")
    return html.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "different preview")
