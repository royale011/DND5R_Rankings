"""Where a combatant really reaches the last five feet below a guarded opening.

The log establishes separation and timing, never sight, cover or a free hand.
This is an eligibility screen, not a roll, intervention or scoring claim.
"""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import lane_results as den
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest


def screen(row, side, arm):
    q = row["q"]
    visits = []
    prior = {}
    for index, (now, _, _, _, v, _) in enumerate(row["steps"]):
        if not v or v.get("room") != "h8":
            continue
        k = v.get("action")
        if k == "own-movement":
            prior[v["id"]] = v
        if k != "blocked-shaft" or v["depth"] != 5 or not v["atMouth"]:
            continue
        p = prior[v["id"]]
        require(
            p["round"] == v["round"]
            and p["position"] is None
            and len(v["atMouth"]) == 1
            and 0 <= v["spent"] <= p["speed"] - v["rise"],
            "unverified arrival",
        )
        actor = v["id"] if side == "full" or v["id"] != "wizard" else "Ref"
        visits.append(
            (index, actor, v["atMouth"][0], now, v["round"], v["spent"], p["speed"] - v["spent"] - v["rise"])
        )
    if not visits:
        return None
    index, actor, enemy, now, rd, paid, left = visits[0]
    # The ordinary program has a stage barrier. It cannot answer whether
    # characters can make legal attacks across it.
    return {
        "grid": q["grid"],
        "level": q["level"],
        "arm": arm,
        "side": side,
        "seed": q["seed"],
        "first": actor,
        "foe": enemy,
        "when": now,
        "round": rd,
        "spent": paid,
        "left": left,
        "turns": len(visits),
        "reason": row["reason"],
        "delivered": int(row["delivered"]),
        "witness": digest(row),
    }


def build(work, report, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    info = den.public(report)
    rows = []
    for tag in den.TESTS:
        for side in ("full", "ref"):
            name = side + "-" + tag
            data = load(work, name)
            require(info["hashes"][name] == digest(data), "different replay")
            for x in data:
                if rec := screen(x, side, tag):
                    rows.append(rec)
    out.mkdir()
    meta = {
        "basis": sha(Path(__file__).read_bytes()),
        "parent": sha((report / "audit.json").read_bytes()),
        "rankEligible": False,
        "files": [save(out, "below", rows)],
    }
    (out / "below.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")


def public(folder=den.PUBLIC):
    meta = json.loads((folder / "below.json").read_bytes())
    require(
        meta["basis"] == sha(Path(__file__).read_bytes())
        and meta["parent"] == sha((folder / "audit.json").read_bytes())
        and not meta["rankEligible"],
        "different arrival filter",
    )
    [(name, n, d)] = meta["files"]
    require(name == "below.csv" and sha((folder / name).read_bytes()) == d, "missing arrival table")
    keys = {x["witness"] for x in den.initial.old.read(folder / "steps.csv.gz")}
    receipts = den.initial.old.read(folder / name)
    require(
        0 < n == len(receipts) == len({r["witness"] for r in receipts})
        and all(x["witness"] in keys for x in receipts),
        "wrong source row",
    )
    return meta


if __name__ == "__main__":
    build(*(Path(v) for v in sys.argv[1:]))
