"""Use authenticated old records only for what they actually observed."""

import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import daystart_report, daystart_scope, fungi_edition
from .chain_catalog import require
from .grid_policy import MODES
from .sortie_results import rows
from .validation import verify_bundle

NOTES = ROOT / "docs/work-notes"
COVE = NOTES / "adventure-policy-evidence/retry-20261217/openings.csv"
WATCH = NOTES / "sortie-20261220/events.csv.gz"


def run(out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "outside only")
    out.mkdir()
    p = fungi_edition.build(out / "dosi")
    verify_bundle(p, p.name)
    require(p.name == daystart_report.verify()["dosi"], "mismatched level kit")
    script = Path(__file__).with_name("daystart_cave.mjs")
    text = script.read_text()
    require(text.count("level:2,seed") == 1, "unexpected episode")
    (out / "daystart.mjs").write_bytes(script.with_name("daystart.mjs").read_bytes())
    f = out / "first.mjs"
    f.write_text(text.replace("level:2,seed", "level:1,seed"))
    import json

    with (out / "first.jsonl").open("xb") as dest:
        subprocess.run(
            ["node", "--v8-pool-size=1", str(f), str(p), json.dumps(list(range(1, 65)))],
            stdout=dest,
            check=True,
            timeout=480,
        )
    verify_bundle(p, p.name)


def crossings(first):
    a = daystart_scope.evidence(first)
    b = rows(daystart_report.PUBLIC / "cave.csv")
    return [dict(level=level, **r) for level, data in [(1, a), (2, b)] for r in data]


def legacy():
    out = []
    series = defaultdict(Counter)
    for x in rows(COVE):
        won, first, depart, returning, arrive = [
            int(x[k]) for k in ("installed", "first", "depart", "returnHides", "reached")
        ]
        cost = 6 * (int(x["lead"]) - 1 + max(0, depart - 1) + max(0, returning - 1))
        require(not won or (first and arrive), "second delivery without first")
        require(first or not depart and not returning and not arrive and not won, "free crossing")
        require(
            x["rankEligible"] == "False"
            and int(x["extraSeconds"]) == cost >= 0
            and int(x["lastObserved"]) >= int(x["observedAt"]) >= cost,
            "lost clock",
        )
        series[x["grid"], x["mode"], x["team"]].update(
            n=1, blocked=1 - first, extra=cost, paid=int(cost > 0), installed=won
        )
    for (grid, plan, team), r in sorted(series.items()):
        out.append(
            {
                "task": "2D",
                "grid": grid,
                "unit": team,
                "plan": plan,
                "n": r["n"],
                "priorClosed": r["blocked"],
                "laterPaid": r["paid"],
                "seconds": r["extra"],
                "confirmed": r["installed"],
                "scope": "partial",
            }
        )
    require(sum(x["n"] for x in out) == 6656, "changed bay coverage")
    series.clear()
    for x in rows(WATCH):
        grid = x["mode"]
        prior, slot, home, when, departure, rank = [
            int(x[k]) for k in ("priorScroll", "priorSlot", "home", "when", "departure", "rank")
        ]
        kind = x["method"]
        require(
            len(x["origin"]) == 64
            and prior + slot <= 1
            and grid in MODES
            and (not home or home >= departure),
            "unknown prior",
        )
        if kind != "none":
            require(
                home
                and when == home + 1 + int(x["plan"] in ("treat", "treatClear"))
                and int(x["travellers"]) >> int(x["payer"]) & 1,
                "return before real arrival",
            )
            require(
                (kind == "scroll" and not prior and not rank and x["reader"] == x["payer"])
                or (kind == "slot" and 7 <= rank <= 9),
                "returned using spent scroll",
            )
        else:
            require(not when, "free departure")
        series[grid, kind].update(
            n=1,
            prior=prior,
            used=int(kind != "none"),
            delay=6 * (when - home) if when else 0,
            confirmed=int(x["met"]),
        )
    require(sum(r["n"] for r in series.values()) == 12668, "changed station coverage")
    for (grid, kind), r in sorted(series.items()):
        out.append(
            {
                "task": "pyarados",
                "grid": grid,
                "unit": "station",
                "plan": kind,
                "n": r["n"],
                "priorClosed": r["prior"],
                "laterPaid": r["used"],
                "seconds": r["delay"],
                "confirmed": r["confirmed"],
                "scope": "partial",
            }
        )
    return out


if __name__ == "__main__":
    run(Path(sys.argv[1]))
