"""Render only the authenticated comparisons and their actual denominators."""

import json
import sys
from pathlib import Path

from .adventure import refuge_report as rr
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

PAGE = ROOT / "docs/weight-preview/refuge.html"
SOURCE = ROOT / "strength/weight-preview/refuge.html"
KEYS = {
    "primary": "arm part",
    "responses": "arm pressure sample",
    "resources": "arm",
    "windows": "retry delay",
    "campaign": "retry aid fresh",
    "trials": "retry arm pressure repeat",
}


def payload(folder=rr.PUBLIC):
    result = {}
    for name, keys in KEYS.items():
        rows = data(folder / (name + ".csv"))
        series = {}
        for row in rows:
            ix = "/".join([row["lane"], *(row[k] for k in keys.split())])
            require(ix not in series, "duplicate group")
            series[ix] = {
                k: int(v) if v.lstrip("-").isdigit() else v
                for k, v in row.items()
                if k not in keys.split() + ["lane"]
            }
        result[name] = series
    require(
        {k: len(v) for k, v in result.items()}
        == {
            "primary": 18,
            "responses": 16,
            "resources": 10,
            "windows": 18,
            "campaign": 36,
            "trials": 216,
        },
        "different conditions",
    )
    return result


def render(folder=rr.PUBLIC, source=SOURCE):
    s = source.read_text()
    require(s.count("@@REFUGE@@") == 1, "template changed")
    return s.replace(
        "@@REFUGE@@", json.dumps(payload(folder), separators=(",", ":"), sort_keys=True)
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale bedside page")
