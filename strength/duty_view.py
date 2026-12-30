"""Offline evidence panel: neither publication scores nor a probability mix."""

import json
import sys
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from .adventure import duty_report as result
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/duty.html"
TEMPLATE = ROOT / "strength/weight-preview/duty.html"


def exposed():
    """Use complete road starts, including paths without a missing appointment."""
    stats = result.totals
    days = stats.base()
    records = result.read_table(result.PUBLIC / "missing.csv.gz")
    seen = set()
    out = {}
    for level, grid, side in product((1, 2), ("square", "alternating"), ("full", "ref")):
        paths = stats.paths(days, "split", "scout", level, grid, side)
        totals = dict.fromkeys(("down", "stable", "adjacent", "threat"), F(0))
        openings = set()
        for r in records:
            if (r["case"], int(r["level"]), r["grid"], r["side"], r["stop"]) != (
                "scout", level, grid, side, "down"
            ):
                continue
            seed = int(r["seed"])
            faces = paths[seed]
            key = faces[int(r["face"])]
            require(
                key[0] == "split" and key not in seen and days[key]["trace"] == r["trace"],
                "unpaired missing patrol",
            )
            seen.add(key)
            weight = F(1, len(faces))
            stable, adjacent = int(r["stable"]), int(r["adjacent"])
            require(0 <= adjacent <= stable <= 3 and days[key]["cargo"] == 1, "unknown casualty or cargo")
            totals["down"] += weight
            totals["stable"] += weight * stable
            totals["adjacent"] += weight * adjacent
            if adjacent:
                openings.add(seed)
                totals["threat"] += weight
        out[f"{level}/{grid}/{side}"] = {
            "seeds": len(openings),
            **{key: float(value) for key, value in totals.items()},
        }
    return out


def model():
    checked = result.public()

    def pack(table, keys, cols, where):
        values = {}
        for r in result.read_table(result.PUBLIC / (table + ".csv")):
            if not where(r):
                continue
            k = "/".join(r[f] for f in keys)
            require(k not in values, "duplicate option")
            values[k] = {field: float(F(r[field])) if r[field] else None for field in cols}
        return values

    score = pack(
        "summary",
        ["plan", "level", "grid", "mode"],
        ["gap"]
        + [
            s + "_" + k
            for s in ("full", "ref")
            for k in ("cargo", "hostage", "village", "dead", "uncertain", "open", "confirmed", "fresh")
        ],
        lambda r: r["case"] == "scout" and r["plan"] in ("split", "night"),
    )
    west = pack(
        "shore",
        ["grid", "edge", "stance"],
        ["n", "confirmed", "complete", "deaths", "earlier", "attacks", "separated"],
        lambda r: r["grid"] != "both" and r["assist"] == "1",
    )
    repeat = pack(
        "return",
        ["grid", "edge", "plan"],
        ["n", "sent", "alone", "den", "chief", "hostage", "successSeeds", "deaths"],
        lambda r: r["grid"] != "both",
    )
    require((len(score), len(west), len(repeat)) == (48, 24, 18), "missing rows")
    return {
        "score": score,
        "west": west,
        "repeat": repeat,
        "primary": checked["primary"],
        "missing": exposed(),
    }


def render():
    body = TEMPLATE.read_text()
    require(body.count("@@DATA@@") == 1, "template")
    return body.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale duty panel")
