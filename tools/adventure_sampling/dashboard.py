"""Build a local single-file comparison. All data comes from checked trial receipts."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import fmean

from play_budget import SUBJECTS
from project import NAMES, csv_bytes

from strength.adventure.chain_catalog import require
from strength.storage import ROOT


def samples(file):
    with file.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def prices(folder):
    if not (folder / "confirm.json").is_file():
        return []
    per = defaultdict(dict)
    for file in ["confirm", "reverse"]:
        for cell in json.loads((folder / (file + ".json")).read_bytes()):
            key = (cell["policy"], file)
            require(
                key not in per[cell["identity"]] and not cell["rankEligible"],
                "duplicate timing",
            )
            per[cell["identity"]][key] = cell
    output = []
    for k, slots in sorted(per.items()):
        for method in ("risk", "exact"):
            lo, hi = [slots[method, f] for f in ("confirm", "reverse")]
            require(
                lo["receipt"] == hi["receipt"]
                and lo["draws"] == hi["draws"]
                and lo["levels"] == hi["levels"],
                "order affected outcome",
            )
        a, b = [
            fmean(slots[x, t]["wall"] for t in ("confirm", "reverse"))
            for x in ("exact", "risk")
        ]
        data = slots["risk", "confirm"]
        size = slots["exact", "confirm"]["draws"]
        output.append(
            {
                "identity": k,
                "full": a,
                "risk": b,
                "fraction": data["draws"] / size,
                "rankEligible": False,
            }
        )
    return output


def render(folders, title, lookup):
    labels = dict(zip(SUBJECTS, NAMES, strict=True)) | lookup
    report = []
    for name, home in folders:
        summary = {
            r["policy"]: {
                k: float(r[k])
                for k in (
                    "confirm",
                    "gradeChanges",
                    "rankReversals",
                    "opposite",
                    "daily",
                    "maxScoreError",
                    "largestOppositePP",
                    "fullStages",
                    "vanished",
                    "spurious",
                )
            }
            for r in samples(home / "study.csv")
        }
        clock = [
            dict(name=labels.get(r["identity"], r["identity"].split("/")[1]), **r)
            for r in prices(home)
        ]
        rows = [
            {
                "name": labels.get(r["identity"], r["identity"].split("/")[1]),
                "policy": r["policy"],
                "tier": r["tier"],
                "goal": r["goal"],
                "estimate": r["estimate"],
                "scoreError": float(r["scoreError"]),
                "n": r["n"],
            }
            for r in samples(home / "by-seat.csv")
        ]
        require(
            len(rows) == 7 * int(summary["exact"]["fullStages"]), "incomplete table"
        )
        report.append({"group": name, "summary": summary, "rows": rows, "clock": clock})
    raw = json.dumps(
        report, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).replace("<", "\\u003c")
    return (
        Path(__file__)
        .with_name("screen.in")
        .read_text()
        .replace("__SCOPE__", title)
        .replace("__DATA__", raw)
    )


def published(root):
    with (
        ROOT
        / "data/strength/repeatability/v2.41.4-strength-1d3c266b34a63cca/两批复算.csv"
    ).open(encoding="utf-8-sig") as f:
        names = {
            r["身份"]: r["中文名"] for r in csv.DictReader(f) if r["书目"] == "same"
        }
    return render(
        [
            ("原组 16 席", root),
            ("验证 13 席", root / "validation"),
            ("复核 13 席", root / "challenge"),
        ],
        "近似计算试验",
        names,
    )


if __name__ == "__main__":
    p = Path(sys.argv[1])
    (p / "screen.html").write_text(published(p))
    rows = prices(p) + prices(p / "challenge")
    (p / "latency.csv").write_bytes(csv_bytes(rows))
