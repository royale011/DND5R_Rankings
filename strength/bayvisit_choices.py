"""Offline access to each observed time and the matching no-visit cohort."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from .adventure import bayvisit_report as visits
from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/bayvisit.html"
PAGE = ROOT / "docs/weight-preview/bayvisit.html"


def values(folder=visits.PUBLIC):
    groups = defaultdict(Counter)
    for item in data(folder / "groups.csv"):
        key = "/".join(item[x] for x in ("mode", "plan", "arm"))
        groups[key].update(
            {f: int(item[f]) for f in ("starts", "delivery", "free", "through")}
        )
    require(
        len(groups) == 20
        and all(
            c["starts"] == 1024 and c["through"] >= c["delivery"] >= c["free"]
            for c in groups.values()
        ),
        "missing matched group",
    )
    times = {
        "/".join((row["case"], row["method"])): {
            k: v if k == "outcome" else int(v) if v else None
            for k, v in row.items()
            if k not in ("case", "method")
        }
        for row in data(folder / "timing.csv")
    }
    require(
        set(times)
        == {
            f"{c}/{m}"
            for c in visits.clock.CASES
            for m in set(visits.work.PROBES.values())
        },
        "wrong clock",
    )
    return {"groups": groups, "timing": times}


def render(source=SOURCE, folder=visits.PUBLIC):
    raw = source.read_text()
    require(raw.count("@@VISIT@@") == 1, "template")
    return raw.replace(
        "@@VISIT@@", json.dumps(values(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale page")
    else:
        Path(sys.argv[1]).write_bytes(render())
