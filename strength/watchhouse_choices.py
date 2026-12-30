"""Read-only 1C comparison. All rates share the same opening denominator."""

import json
from collections import Counter, defaultdict
from pathlib import Path

from .adventure.captive_report import data
from .adventure.chain_catalog import require
from .adventure.watchhouse_report import PUBLIC
from .storage import ROOT

SOURCE = ROOT / "strength/weight-preview/watchhouse.html"
PAGE = ROOT / "docs/weight-preview/watchhouse.html"


def values(folder=PUBLIC):
    groups = defaultdict(Counter)
    for r in data(folder / "openings.csv"):
        batch = r["seed"][:2]
        require(batch in ("29", "30"), "unknown series")
        for part in ("all", batch):
            k = "/".join([r["mode"], r["plan"], part, r["policy"]])
            groups[k].update(
                {
                    field: int(v)
                    for field, v in r.items()
                    if v and field not in ("seed", "plan", "policy", "mode")
                }
            )
    for k, v in groups.items():
        require(
            v["trials"] == (1024 if "/all/" in k else 512)
            and v["delivery"] == v["prior"] - v["newLoss"] + v["back"]
            and v["delivery"] + v["down"] + v["yielded"] == v["entries"]
            and v["desk"] + v["separate"] == v["down"] + v["yielded"],
            "wrong partition",
        )
        if "lane" in v:
            require(
                v["delivery"]
                == sum(v[a] for a in ("lane", "tired", "ongoing", "street")),
                "wrong exit partitions",
            )
    return groups


def render(folder=PUBLIC, template=SOURCE):
    html = template.read_text()
    require(html.count("@@CASES@@") == 1, "template")
    return html.replace(
        "@@CASES@@", json.dumps(values(folder), sort_keys=True, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "stale view")
    else:
        Path(sys.argv[1]).write_bytes(render())
