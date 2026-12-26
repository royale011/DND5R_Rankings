"""When can another assigned responder arrive? No attack is granted by this bound."""

import json
import sys
from collections import Counter
from pathlib import Path

from . import support_aisle as aisle
from . import support_gate as gate
from . import support_report as report
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .validation import digest


def opportunity(seed, n, alt, v):
    post = aisle.g.POST
    team = aisle.reserve.response(seed, n, alt, rounds=3)
    # Other assigned responders only. Retain actual door-opening costs
    # but make no claim that two units can finish in the same square.
    waiting = [
        x for x in team["staff"] if x["point"] == post and x["guard"] != v["spot"]
    ]
    end = next((r[0] for r in v["steps"] if r[1] == "move" and r[3] >= 15), v["end"])
    blocked = next((r[0] for r in v["steps"] if r[1] == "grab" and not r[5]), None)
    require(blocked is None or blocked < end, "grab outside the tested window")
    start = v["start"]
    if not waiting:
        return "none", None, blocked, end
    lead = min(waiting, key=lambda s: (s["arrival"], s["feet"], s["guard"]))
    reached = 7506 + 6 * lead["arrival"]
    require(
        lead["first"] > lead["wave"]
        and lead["guard"] not in aisle.reserve.watch.ACTIVE
        and lead["arrival"] >= lead["first"]
        and lead["feet"] <= 60 * (lead["arrival"] - lead["first"] + 1),
        "instant guard",
    )
    return (
        ("prior" if reached < start else "window" if reached < end else "later"),
        lead,
        blocked,
        end,
    )


def build():
    cards = json.loads((report.night.old.PUBLIC / "evidence.json").read_bytes())[
        "roles"
    ]
    existing = {
        (r["seed"], r["repeat"], r["mode"], r["plan"]): r["trace"]
        for r in data(report.PUBLIC / "posts.csv.gz")
    }
    rows = []
    for plan, alt, q, i, _, v in gate.groups(cards):
        seed = q["seed"]
        mode = aisle.grid.MODES[int(alt)]
        require(
            existing.pop((str(seed), str(i), mode, plan)) == digest(v),
            "different clock",
        )
        window, lead, contact, end = opportunity(seed, i, alt, v)
        if contact is None:
            continue
        rows.append(
            dict(
                seed=seed,
                repeat=i,
                mode=mode,
                plan=plan,
                at=v["start"],
                caught=contact,
                through=end,
                coverage=window,
                posted=v["spot"],
                next=lead["guard"] if lead else None,
                earliest=7506 + 6 * lead["arrival"] if lead else None,
                feet=lead["feet"] if lead else None,
                action=lead["act"] if lead else None,
            )
        )
    require(not existing, "lost cohort")
    return rows


def verify(folder=report.PUBLIC):
    rows = build()
    require(
        data(folder / "reserve.csv")
        == [{k: str(v) if v is not None else "" for k, v in r.items()} for r in rows],
        "wrong timing",
    )
    return Counter((r["mode"], r["plan"], r["coverage"]) for r in rows)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        dest = Path(sys.argv[1])
        require(not (dest / "reserve.csv").exists(), "fresh output")
        print(save(dest, "reserve", build()))
    else:
        print(verify())
