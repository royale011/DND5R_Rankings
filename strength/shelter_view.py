"""Small self-contained viewer for the 4D replays. Only measured combinations."""

import argparse
import csv
import io
import json
from pathlib import Path

from .adventure import shelter_report as report
from .adventure import shelter_tables as tables
from .adventure.field_profiles import require
from .adventure.live_pilot import ROOT, sha, write

TEMPLATE = Path(__file__).with_name("weight-preview") / "shelter.html"
PAGE = ROOT / "docs/weight-preview/shelter.html"
FIELDS = (
    "n",
    "full",
    "strictSafe",
    "safe",
    "late",
    "alt",
    "planSafe",
    "planOpen",
    "stress",
    "stopped",
    "denied",
    "broken",
    "actionSurge",
    "strikes",
    "under",
    "teleport",
    "door",
    "chased",
    "ethereal8",
    "ethereal9",
    "deathCases",
    "ownDead",
    "peersDead",
    "unjoined",
    "observedLimit",
    "wall",
    "wallLost",
    "heldBeforeLoss",
    "salvo",
    "heal",
    "wish",
)


def panel(root=report.PUBLIC):
    meta = json.loads((root / "summary.json").read_bytes())
    require(not meta["rankEligible"] and not meta["complete"], "study only")

    def read(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == meta["files"][name], "different rows")
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))

    def key(r):
        return tuple(
            r[c]
            for c in ("series", "class", "plan", "route", "condition", "grid", "panel")
        )

    counts = {}
    for r in read("teams.csv"):
        k = key(r)
        n = int(r["n"])
        require(
            k not in counts
            and k[5] not in meta["ruling"]["quarantined"]
            and n == (64 if k[-1] == "all" else 32),
            "mixed teams",
        )
        a = {name: int(r[name]) for name in FIELDS}
        require(
            0 <= a["stress"] <= a["strictSafe"] <= a["safe"] <= a["planSafe"] <= n
            and a["planSafe"] + a["planOpen"] <= n
            and a["planSafe"] == a["safe"] + a["alt"]
            and a["safe"] == a["strictSafe"] + a["late"],
            "incorrect credit",
        )
        counts[k] = a
    data = {}
    for r in read("net.csv"):
        k = key(r)
        s, _w, g, m, c, mode, part = k
        if s == "base" and (g, m, c) not in [
            ("two", "pair", "step"),
            ("two", "pair", "east"),
            ("two", "pair", "reserve"),
            ("two", "linked", "west"),
            ("now", "linked", "west"),
            ("one", "linked", "west"),
            ("now", "walk", "west"),
            ("two", "rally", "west"),
            ("after", "linked", "west"),
        ]:
            continue
        ref = tables.control(s, g, m, c, mode, part)
        label = "/".join(k)
        v = data.setdefault(label, {"own": counts[k], "ref": counts[ref]})
        method = r["measure"]
        require(
            method in ("main", "observed", "strict", "rally") and method not in v,
            "unbound measure",
        )
        arr = [
            float(r[z])
            for z in ("low", "high", "refLow", "refHigh", "netLow", "netHigh")
        ]
        lo, hi, a, b, x, y = arr
        require(
            0 <= lo <= hi <= 100
            and 0 <= a <= b <= 100
            and abs(x - lo + b) < 0.000002
            and abs(y - hi + a) < 0.000002,
            "wrong score",
        )
        v[method] = arr
    require(data and all(len(v) == 6 for v in data.values()), "missing matched data")
    return {"ruler": meta["ruling"]["primary"], "cases": data}


def page(root=report.PUBLIC, template=TEMPLATE):
    body = template.read_text()
    require(body.count("__ROWS__") == 1, "missing template block")
    return body.replace(
        "__ROWS__", json.dumps(panel(root), allow_nan=False, separators=(",", ":"))
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT), "external preview only")
        write(args.out, page())
    else:
        require(PAGE.read_bytes() == page(), "stale result")
