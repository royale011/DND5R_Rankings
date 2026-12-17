"""Offline clock and threat comparison. No connection to official rating coefficients."""

import argparse
import csv
import io
import json
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from .adventure import outpost_report as data
from .adventure.field_profiles import require
from .adventure.live_pilot import ROOT, sha, write

TEMPLATE = Path(__file__).with_name("weight-preview") / "workshop.html"
PAGE = ROOT / "docs/weight-preview/workshop.html"
PLANS = ("now", "inside", "one", "two", "held", "after")


def panel(root=data.PUBLIC):
    index = json.loads((root / "summary.json").read_bytes())
    require(
        index["rankEligible"] is False
        and not index["ruler"]["quarantined"]
        and index["ruler"]["primary"] == "square",
        "review quarantined measurements before updating controls",
    )

    def rows(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == index["files"][name], "different results")
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))

    result = {}
    for r in rows("teams.csv"):
        if r["batch"] != "door":
            continue
        k = r["grid"], r["class"], r["plan"]
        require(
            k not in result and int(r["n"]) == 64 and int(r["reached"]) == 64,
            "wrong starts",
        )
        cells = {
            c: int(r[c])
            for c in (
                "pillar",
                "body",
                "crossed",
                "exposed",
                "certified",
                "confirmed5",
                "met5",
                "met",
                "doors",
                "third",
                "selfDead",
                "peersDead",
                "cures",
            )
        }
        require(
            cells["certified"] + cells["exposed"] <= cells["crossed"]
            and cells["confirmed5"] <= cells["met5"] <= cells["met"],
            "inconsistent counts",
        )
        for outcome, low, high in [
            ("local", cells["certified"], cells["certified"] + cells["exposed"]),
            ("rally", cells["confirmed5"], cells["met5"]),
        ]:
            for side, n in [("Low", low), ("High", high)]:
                value = F(85 * (cells["pillar"] + n) + 30 * cells["body"], 128)
                require(value == F(r[outcome + side]), "wrong award basis")
                cells[outcome + side] = float(value)
        result[k] = cells
    require(
        result.keys() == set(product(data.grid_policy.MODES, data.field.SEATS, PLANS)),
        "incomplete panel",
    )
    return {"/".join(k): v for k, v in result.items()}


def page(template=TEMPLATE):
    html = template.read_text(encoding="utf-8")
    require(html.count("@@TRIALS@@") == 1, "invalid template")
    return html.replace(
        "@@TRIALS@@",
        json.dumps(panel(), separators=(",", ":"), sort_keys=True).replace(
            "<", r"\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT), "external build")
        write(args.out, page())
    else:
        require(page() == PAGE.read_bytes(), "stale preview")
