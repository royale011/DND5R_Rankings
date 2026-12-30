"""Separate improvements to one team from changes in its lead over a replacement."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import (
    lane_compare,
    lane_high_report,
    lane_obstacle,
    lane_results,
    lane_trio_report,
)
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify


def compare(scope, grid, objective, first, last, n, actor, replacement, bounds):
    x, y = int(actor), int(replacement)
    return {
        "site": scope,
        "grid": grid,
        "goal": objective,
        "before": first,
        "after": last,
        "n": n,
        "own": x,
        "ref": y,
        "net": x - y,
        "direction": classify((x, x), (y, y)),
        "withOpen": bounds,
    }


def collect(folder):
    def read(name):
        return lane_results.initial.old.read(folder / (name + ".csv"))

    rows = []
    for r in read("changes"):
        if r["part"] == "all":
            rows.append(
                compare(
                    "1A-L" + r["level"],
                    r["grid"],
                    "delivery",
                    r["before"],
                    r["after"],
                    r["n"],
                    r["full"],
                    r["ref"],
                    r["withOpen"],
                )
            )
            require(
                int(r["net"]) == rows[-1]["net"] and r["label"] == rows[-1]["direction"], "inconsistent gap"
            )
    for r in read("interventions"):
        if r["part"] == "all":
            # T3 open counts are people, not unknown task completions.
            rows.append(
                compare(
                    r["day"],
                    r["grid"],
                    "delivery",
                    r["before"],
                    r["after"],
                    r["n"],
                    r["Wizard"],
                    r["Ref"],
                    "not-estimated",
                )
            )
            require(r["label"] == rows[-1]["direction"], "trio gap")
    scores = {(r["site"], r["grid"], r["who"]): r for r in read("higher")}
    for day, tasks in (("4A", ("dragon", "clear", "delivery")), ("4D", ("pillar", "exit", "mage"))):
        for mode in ("square", "alternating"):
            for j, task in enumerate(tasks):
                delta = []
                intervals = []
                for side in ("Cleric", "Ref"):
                    a = scores[day, mode, side]
                    old, new = "prior" + str(j), "after" + str(j)
                    change = int(a[new]) - int(a[old])
                    delta.append(change)
                    intervals.append((change - int(a[old + "Open"]), change + int(a[new + "Open"])))
                rows.append(compare(day, mode, task, "prior", "after", a["n"], *delta, classify(*intervals)))
    require(len(rows) == 112, "unexpected set of contrasts")
    summary = read("history")
    for group, sites in (("13", ("station", "colossus")), ("4", ("4A", "4D"))):
        for col in ("direction",) if group == "13" else ("direction", "withOpen"):
            counts = Counter(r[col] for r in rows if r["site"] in sites)
            summary.append(
                dict(
                    scope="lane-" + group + "-" + col,
                    n=sum(counts.values()),
                    **{k: counts[k] for k in LABELS},
                )
            )
    return rows, summary


def verified(folder):
    from . import lane_below

    lane_below.public(folder)
    a = lane_results.public(folder)
    side = lane_compare.public(folder)
    high = lane_high_report.public(folder)
    lane_trio_report.public(folder)
    extra = lane_obstacle.public(folder)
    modes = (a, *high["geometry"].values(), extra["geometry"], side["street"], side["mounted"], side["cove"])
    return "alternating" if any(m["primary"] == "alternating" for m in modes) else "square"


def basis(folder):
    return {
        f.name: sha(f.read_bytes())
        for f in [
            Path(__file__),
            *(
                folder / n
                for n in (
                    "audit.json",
                    "cross.json",
                    "third.json",
                    "high.json",
                    "obstruction.json",
                    "below.json",
                )
            ),
        ]
    }


def build(folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external evidence")
    primary = verified(folder)
    rows, summary = collect(folder)
    info = {
        "primary": primary,
        "basis": basis(folder),
        "rankEligible": False,
        "files": [save(folder, "directions", rows), save(folder, "cumulative", summary)],
    }
    (folder / "scope.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(folder)


def public(folder=lane_results.PUBLIC):
    meta = json.loads((folder / "scope.json").read_bytes())
    require(
        not meta["rankEligible"] and meta["basis"] == basis(folder) and meta["primary"] == verified(folder),
        "stale joint checks",
    )
    for (file, n, h), name, rows in zip(
        meta["files"], ("directions.csv", "cumulative.csv"), collect(folder), strict=True
    ):
        require(
            file == name
            and len(rows) == n
            and sha((folder / file).read_bytes()) == h
            and lane_results.initial.old.read(folder / file)
            == [{k: str(v) for k, v in r.items()} for r in rows],
            "changed direction",
        )
    return meta


if __name__ == "__main__":
    build(Path(sys.argv[1]))
