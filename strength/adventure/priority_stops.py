"""Keep a missing receipt separate from a proven loss. A later 1 HP is not an escape."""

import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import junction_clock as clock
from . import priority_audit as a
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest


def endpoint(x):
    last = x["log"][-1]
    require(
        last["type"] == "finish" and last["reason"] == x["reason"] and len(last["group"]) == 4,
        "missing last step",
    )
    return {
        "reason": x["reason"],
        "time": last["time"],
        "standing": sum(g[0] > 0 and not g[1] for g in last["group"]),
        "laterPositive": sum(g[1] > 0 and not g[2] for g in x["remaining"]),
        "deadAtStop": sum(g[1] for g in last["group"]),
        "defeated": int(x["checkpoint"]["road"]["lost"]),
    }


def locate(verified, day, hold, checked):
    meta = a.runs.gate.public()
    original = a.j.parent.public()
    wanted = {r["execution"] for r in a.archived() if r["model"] in (*a.runs.ORDERS, a.AUTONOMY)}
    for side in a.SIDES:
        wanted.update(r["execution"] for r in load(checked, side)["rows"])
    out = {}
    for side in a.SIDES:
        for arm in (*a.runs.ORDERS, "regroup"):
            key = arm + "-" + side
            new = load(hold, key)
            require(load(checked, side)["raw"][key] == [len(new), digest(new)], "repeat drift")
            prior = clock.rows(verified, day / "day", arm, side, original)
            corrected = load(day / "clock", key)
            require(meta["runs"]["clock/" + key] == [len(corrected), digest(corrected)], "clock drift")
            active = {a.addr(r): r for r in corrected}
            for rows in (new, [active.get(a.addr(x), x) for x in prior]):
                for r in rows:
                    h = digest(r)
                    if h in wanted:
                        out[h] = endpoint(r)
            print(key, len(out), len(wanted), flush=True)
    require(set(out) == wanted, "missing endpoint")
    if (checked / "stops.gz").exists():
        require(load(checked, "stops") == out, "changed evidence")
    else:
        record(checked, "stops", out)


def stage(r):
    if r["defeated"]:
        return "road"
    return {
        "no-response": "h6",
        "cave-open": "h8",
        "mouth-open": "entrance",
        "split-open": "split",
        "below-open": "base",
        "no-returner": "return",
        "returned-without-hostage": "back",
        "delivered": "both",
    }[r["reason"]]


def partition(source, rows, stops):
    groups = {}
    for r in rows:
        if r["model"] not in (*a.runs.ORDERS, a.AUTONOMY):
            continue
        t = stops[r["execution"]]
        require(
            t["defeated"] == (r["plan"] == "lost")
            and 0 <= t["deadAtStop"] <= r["dead"]
            and 0 <= t["standing"] <= 4 - t["deadAtStop"]
            and 0 <= t["laterPositive"] <= 4 - r["dead"],
            "inconsistent stop",
        )
        key = (source, r["level"], r["grid"], r["model"], r["side"], stage(t))
        group = groups.setdefault(key, Counter())
        group.update(
            {
                "n": 1,
                "cargo": r["cargo"],
                "missingCargo": r["cargoUnknown"],
                "closedCargo": 1 - r["cargo"] - r["cargoUnknown"],
                "escort": r["escort"],
                "openEscort": r["open"],
                "closedEscort": 1 - r["escort"] - r["open"],
                "noActor": int(t["standing"] == 0),
                "cargoNoActor": int(t["standing"] == 0) * r["cargoUnknown"],
                "cargoLater": int(t["standing"] == 0 and t["laterPositive"] > 0) * r["cargoUnknown"],
                "dead": r["dead"],
                "unlocated": r["unknown"],
            }
        )
    cols = ["source", "level", "grid", "model", "side", "stage"]
    return [{**dict(zip(cols, k, strict=True)), **groups[k]} for k in sorted(groups)]


if __name__ == "__main__":
    v, d, r, o = (Path(p) for p in sys.argv[1:])
    require(not o.resolve().is_relative_to(ROOT.resolve()), "external only")
    locate(v, d, r, o)
