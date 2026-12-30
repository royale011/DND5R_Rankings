"""Unresolved observations after extracting casualties. No invented rescue probabilities."""

import csv
import sys
from fractions import Fraction
from pathlib import Path

from strength.adventure.departure.routine_runner import load
from strength.adventure.field_profiles import require
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/seagrow-rescue-20261218"


def exposure(rows):
    """Partition the still-unknown gift endpoints. A ceiling need not be attainable."""
    require(all(x["verified"] and "U" not in x["status"] for x in rows), "unresolved combat")
    unobserved = [r for r in rows if "S" in r["status"]]
    got = sum(r["received"] is not None for r in rows)
    dead = sum(x["status"] == "DDDD" for x in rows)
    require(len(unobserved) + dead + got == len(rows), "unclassified room state")
    require(
        all(r["active"] and set(r["status"]) <= set("SD") and not r["safe"] for r in unobserved),
        "missing hostile context",
    )
    serpent = [r for r in unobserved if "fire-snake" in r["active"]]
    drakes = [r for r in unobserved if "fire-snake" not in r["active"]]
    return dict(
        n=len(rows),
        gift=got,
        dead=dead,
        pending=len(unobserved),
        serpent=len(serpent),
        drakes=len(drakes),
        snakeAtDoor=sum(r["snake"] % 2 for r in serpent),
        pastReach=sum(any(r["escapedBefore"]) for r in drakes),
        notYetOpen=sum(r["opened"] is None for r in unobserved),
        allUnconscious=sum(r["status"] == "SSSS" for r in unobserved),
    )


def compare(rows):
    result = []
    for mode in ("clear", "normal", "cover", "pull"):
        group = [x for x in rows if x["condition"] == "primary" and x["response"] == mode]
        for batch in [0, 1, 2]:
            for role in ("regular", "translation"):
                xs = [
                    [x for x in group if x["key"] == k and (not batch or x["part"] == batch)]
                    for k in [role, "reference"]
                ]

                def cell(r):
                    return (r["seed"], r["geometry"], r["policy"])

                require(
                    {(cell(r), r["armor"]) for r in xs[0]}
                    == {(cell(r), arm) for r in xs[1] for arm in (True, False)}
                    and len(xs[0]) == 2 * len(xs[1]) > 0,
                    "different openings",
                )
                a, b = map(exposure, xs)
                margin = Fraction(a["gift"], a["n"]) - Fraction(b["gift"], b["n"])
                out = dict(role=role, mode=mode, batch=batch, **a, **{"ref_" + k: v for k, v in b.items()})
                for k in ("pending", "drakes", "serpent"):
                    # Change only that class of unresolved results. This is
                    # a sensitivity test, not a forecast or attainable policy.
                    out[k + "Floor"] = float(100 * (margin - Fraction(b[k], b["n"])))
                    out[k + "Ceiling"] = float(100 * (margin + Fraction(a[k], a["n"])))
                out["confirmedGap"] = float(100 * margin)
                result.append(out)
    return result


def write(dest):
    require(not dest.resolve().is_relative_to(ROOT), "external output only")
    primary = load(DATA / "trials.json.gz")
    second = load(DATA / "repeat/trials.json.gz")
    require(
        not primary["repeat"] and second["repeat"] and primary["paths"] == second["paths"],
        "different versions",
    )
    rows = [
        dict(panel=tag, **r)
        for tag, src in [("original", primary), ("repeat", second)]
        for r in compare(src["rows"])
    ]
    with dest.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    write(Path(sys.argv[1]))
