"""Build an offline 4D comparison from sealed counts. It cannot write a rating."""

import argparse
import csv
import io
import json
from pathlib import Path

from .adventure import pursuit_report as report
from .adventure.field_profiles import require
from .adventure.live_pilot import ROOT, sha, write

TEMPLATE = Path(__file__).with_name("weight-preview") / "pursuit.html"
PAGE = ROOT / "docs/weight-preview/pursuit.html"


def panel(root=report.PUBLIC):
    summary = json.loads((root / "summary.json").read_bytes())
    require(
        summary["rankEligible"] is False and not summary["complete"], "conditional only"
    )

    def rows(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == summary["files"][name], "modified " + name)
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))

    def key(r, who=None):
        return "/".join(
            [
                r["grid"],
                who or r["class"],
                r["gate"],
                r["method"],
                r["condition"],
                r["panel"],
            ]
        )

    counts = {}
    for r in rows("teams.csv"):
        if r["grid"] in summary["ruling"]["quarantined"]:
            continue
        k = key(r)
        require(
            k not in counts and int(r["n"]) == int(r["resolved"]) + int(r["alarm"]),
            "repeated or missing team",
        )
        counts[k] = {
            c: int(r[c])
            for c in (
                "n",
                "resolved",
                "alarm",
                "standing",
                "disabled",
                "denied",
                "crossed",
                "eligible",
                "unknown",
                "firstFree",
                "stress",
                "verifiedByReplay",
                "contact",
                "north",
                "selfDead",
                "peerDead",
                "paidDoors",
                "paidTeleport",
                "counteredTeleport",
                "openEnd",
                "endApart",
            )
        }
    out = {}
    for r in rows("net.csv"):
        if r["grid"] in summary["ruling"]["quarantined"] or r["measure"] == "crossed":
            continue
        k = key(r)
        a, b = counts[k], counts[key(r, "Ref")]
        p = out.setdefault(k, {"a": a, "b": b})
        metric = r["measure"]
        require(
            metric in ("actual", "next", "verified", "rally")
            and metric not in p
            and int(r["n"]) == a["n"] == b["n"],
            "mixed comparison",
        )
        p[metric] = [
            float(r[c])
            for c in ("low", "high", "refLow", "refHigh", "netLow", "netHigh")
        ]
        lo, hi, rlo, rhi, x, y = p[metric]
        require(
            0 <= lo <= hi <= 100
            and 0 <= rlo <= rhi <= 100
            and abs(x - lo + rhi) < 0.00002
            and abs(y - hi + rlo) < 0.00002,
            "false difference",
        )
    require(out and all(len(x) == 6 for x in out.values()), "missing measure")
    return {"primary": summary["ruling"]["primary"], "data": out}


def page(root=report.PUBLIC, template=TEMPLATE):
    text = template.read_text()
    require(text.count("__STUDY__") == 1, "missing declaration")
    return text.replace(
        "__STUDY__", json.dumps(panel(root), separators=(",", ":"), allow_nan=False)
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.out:
        require(not args.out.resolve().is_relative_to(ROOT), "external preview only")
        write(args.out, page())
    else:
        require(PAGE.read_bytes() == page(), "stale view")
