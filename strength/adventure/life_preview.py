"""Build the offline comparison using verified, precomputed results only."""

import argparse
import csv
import io
import json
from collections import defaultdict
from pathlib import Path

from . import life_trial as trial
from .field_profiles import require
from .live_pilot import ROOT, sha, write

OUTPUT = ROOT / "docs/weight-preview/survival.html"
TABLES = ("screen", "net", "fresh-net", "arms", "fresh-arms", "timing")
METRICS = ("task", "self", "allies", "survival", "w05", "w10", "w15")


def preview(root=trial.PUBLIC):
    meta = json.loads((root / "summary.json").read_bytes())
    require(
        meta["rankEligible"] is False
        and meta["shares"] == list(trial.SHARES)
        and meta["protected"] == sorted(trial.UNTOUCHED),
        "not the trial",
    )
    data = defaultdict(dict)
    for name in TABLES:
        key = name + ".csv"
        raw = (root / key).read_bytes()
        require(sha(raw) == meta["files"][key], "different comparison")
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if name == "timing":
                data[name][r["opening"] + "-" + r["aura"]] = [
                    float(r[k])
                    for k in ("pillar", "rogueDead", "task", "netTask", "netSurvival")
                ]
                continue
            if name == "screen":
                if r["arm"] != "net" or r["scope"] not in ("stage", "levels"):
                    continue
                label = r["id"] + "/" + r["team"]
            else:
                label = "/".join(r[k] for k in ("study", "order", "layout", "target"))
            rows = data[name].setdefault(label, {})
            c = r["class"]
            require(c not in rows, "duplicate displayed condition")
            if name.endswith("arms"):
                rows[c] = [
                    int(r[k])
                    for k in (
                        "n",
                        "pillar",
                        "through",
                        "stoppedMage",
                        "ownDeath",
                        "otherDeaths",
                        "lift",
                        "lay",
                        "broken",
                    )
                ]
            else:
                rows[c] = [
                    int(r.get("n", r.get("runs"))),
                    *[[float(r[k + "Low"]), float(r[k + "High"])] for k in METRICS],
                ]
    for name in TABLES[:-1]:
        for rows in data[name].values():
            require(
                set(rows)
                == set(trial.CLASSES) | ({"Ref"} if name.endswith("arms") else set()),
                "incomplete display",
            )
    require(
        len(data["screen"]) == 15
        and len(data["net"]) == 24
        and len(data["fresh-net"]) == 9
        and len(data["timing"]) == 6
        and data["net"].keys() == data["arms"].keys()
        and data["fresh-net"].keys() == data["fresh-arms"].keys(),
        "missing arms",
    )
    template = Path(__file__).with_name("life_view.html").read_text(encoding="utf-8")
    marker = "/*LIFE_DATA*/null"
    require(template.count(marker) == 1, "invalid template")
    return template.replace(
        marker,
        json.dumps(
            data, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).replace("<", r"\u003c"),
    ).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=trial.PUBLIC)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    page = preview(args.root)
    if args.out:
        require(
            not args.out.resolve().is_relative_to(ROOT), "generate outside repository"
        )
        write(args.out, page)
    else:
        require(OUTPUT.read_bytes() == page, "rebuild preview")
