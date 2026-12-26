"""Reconstruct the choice made with the ledger, verify both counterfactual orders."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import priority_runs as runs
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest

j = runs.trial
audit = j.parent.audit
addr = j.run.TRIAL.addr
SIDES = j.run.SIDES
AUTONOMY = "regular-unknown"
KEYS = ("level", "seed", "grid", "side", "model", "plan", *j.FIELDS, "rescued8", "execution")


def archived():
    for r in j.parent.prior.data(j.PUBLIC / "runs.csv.gz"):
        if r["model"] in (*runs.ORDERS, AUTONOMY, "camp", "regroup"):
            yield {
                k: int(r[k]) if k not in ("side", "model", "plan", "execution", "grid") else r[k]
                for k in KEYS
            }


def earlier(x):
    c = x["checkpoint"]
    return {
        k: c.get(k) for k in ("capture", "guard", "clear", "flight", "bolted", "location", "escort", "tracks")
    }


def audit_side(folder, side):
    own = {}
    grids = {}
    fingerprint = {}
    q = {}
    for arm in (*runs.ORDERS, "probe", "regroup"):
        key = arm + "-" + side
        rows = load(folder, key)
        queries = runs.questions(side, arm) if arm in runs.ORDERS else runs.control_queries(side, arm, folder)
        require([r["q"] for r in rows] == queries, "inputs changed")
        fingerprint[key] = [len(rows), digest(rows)]
        q[arm] = {addr(x): x for x in rows}
        require(len(q[arm]) == len(rows), "duplicate condition")
    groups = {mode: {k[:2]: None for k in q["deliver"] if k[-1] == mode} for mode in j.grid.MODES}
    for arm in (*runs.ORDERS, "regroup"):
        pairs = {k: dict(v) for k, v in groups.items()}
        for (level, seed, mode), v in q[arm].items():
            pairs[mode][level, seed] = v
        grids[arm + "-" + side] = j.grid.choose(pairs, audit.geometry)
    for key, o in q["probe"].items():
        a, b = q["deliver"][key], q["pursue"][key]
        audit.earlier(a, b)
        choices = j.audit.witness(o, a, b)
        selected = choices["regular", "unknown"] if choices else "lost"
        for arm in (*runs.ORDERS, "regroup"):
            if key not in q[arm]:
                continue
            x = q[arm][key]
            if arm == "regroup":
                require(
                    o["won"]
                    and x["haul"]["pre"] == o["pre"]
                    and x["haul"]["rested"] == o["rested"]
                    and earlier(x) == earlier(b)
                    and j.audit.state(o["rested"], x["haul"]["rests"][0]["before"]),
                    "recovery or testimony changed",
                )
            d = audit.inspect(x, side, camp=arm == "regroup")
            z = j.parent.project(x, side, arm, d)
            require(bool(z["won"]) == o["won"], "different road outcome")
            v = dict(
                z,
                model=arm,
                plan=arm if o["won"] else "lost",
                rescued8=int(z["release"] is not None and z["release"] <= 8 * 3600),
            )
            own[key, arm] = {**{k: v[k] for k in KEYS}, "reason": x["reason"]}
        if selected == "lost":
            require(
                all(own[key, "deliver"][f] == own[key, "pursue"][f] for f in j.FIELDS), "changed road loss"
            )
        source = own[key, "deliver" if selected == "lost" else selected]
        own[key, AUTONOMY] = dict(source, model=AUTONOMY)
    return {"side": side, "grids": grids, "raw": fingerprint, "rows": list(own.values())}


def check(folder, target):
    require(not target.resolve().is_relative_to(ROOT.resolve()), "external evidence only")
    target.mkdir(parents=True, exist_ok=True)
    parent = runs.gate.public()
    for side in SIDES:
        data = audit_side(folder, side)
        data["parent"] = digest(parent)
        if (target / (side + ".gz")).exists():
            require(load(target, side) == data, "inconsistent derivation")
        else:
            record(target, side, data)
        print(side, len(data["rows"]), data["grids"], digest(data), flush=True)


if __name__ == "__main__":
    check(Path(sys.argv[1]), Path(sys.argv[2]))
