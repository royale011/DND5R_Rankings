"""Verify revised rows against old executions, not just the new aggregate."""

import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import approach_travel as fix
from . import approach_verify as audit
from .approach_verify import keys as batches
from .chain_catalog import require
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest

I = audit.I
j = audit.j


def cross(root, name, old):
    pack = load(root, name + "-proof")
    replaced = load(root, name + "-return")
    rows = load(root, name)
    changed = [v for v in old if fix.needs(v)]
    require(
        digest(old) == pack["parent"]
        and digest(rows) == pack["result"]
        and digest(replaced) == pack["replay"]
        and [v["q"] for v in changed] == [v["q"] for v in replaced],
        "incomplete correction",
    )
    for a, b, p in zip(changed, replaced, pack["cases"], strict=True):
        require(
            fix.before(a, b) == p["legs"]
            and digest(a) == p["prior"]
            and digest(b) == p["current"]
            and p["before"] == a["haul"].get("safe")
            and p["after"] == b["haul"].get("safe"),
            "wrong return record",
        )
    mapping = {I.a.addr(x): x for x in replaced}
    require(
        all(mapping.get(I.a.addr(origin), origin) == v for origin, v in zip(old, rows, strict=True)),
        "invalid reuse",
    )
    pack["affected"] = len(changed)
    return rows, pack


def verify(old, first, wagon, initial, source, routes, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external record")
    out.mkdir(parents=True, exist_ok=True)
    prior = audit.run.programs(initial, source)
    codes = fix.programs(source, prior, routes, True)
    fixed = fix.programs(old / "clock", I.a.runs.gate.public()["clock"]["deliver"], routes / "joint", False)
    require(fixed == load(routes / "joint", "links"), "whole party control missing")
    for arm, src, side in batches():
        name = f"{arm}-{src}-{side}"
        raw = load(source, name)
        data, pack = cross(routes, name, raw)
        require([v["q"] for v in data] == audit.run.questions(src, side, arm), "different roster")
        obs = I.observations(old, first, src, side)
        groups = {m: {k[:2]: None for k in obs if k[2] == m} for m in I.MODES}
        results = []
        profiles = {lv: I.sheet(old / "clock", lv, side) for lv in (1, 2)}
        for x in data:
            k = I.a.addr(x)
            groups[k[2]][k[:2]] = x
            r = audit.audit.verify(x, obs[k], side, arm, profiles[k[0]])
            results.append(dict(r, source=src))
        mask = j.grid.choose(groups, j.parent.audit.geometry)
        corrections = {name: pack}
        compare = []
        if arm == "assemble":
            tag = f"deliver-{src}-{side}"
            base = audit.delivered(old, wagon, first, src, side)
            joint, trace = cross(routes / "joint", tag, list(base.values()))
            corrections[tag] = trace
            adjusted = {I.a.addr(x): x for x in joint}
            pair = {m: {k[:2]: r for k, r in adjusted.items() if k[2] == m} for m in I.MODES}
            second = j.grid.choose(pair, j.parent.audit.geometry)
            if second["quarantined"]:
                mask["quarantined"]["joint"] = second["quarantined"]
                mask["primary"] = second["primary"]
            compare = audit.check_receipts(data, old, first, wagon, src, side, adjusted)
        result = {
            "rows": results,
            "grid": mask,
            "programs": codes,
            "raw": [len(data), pack["result"]],
            "compare": compare,
            "repair": corrections,
            "marker": audit.marker(),
            "archive": sha((routes / (name + ".gz")).read_bytes()),
        }
        if (out / (name + ".gz")).exists():
            require(load(out, name) == result, "changed receipt")
        else:
            record(out, name, result)
        print(name, len(results), Counter(r["status"] for r in results), mask["primary"], flush=True)


if __name__ == "__main__":
    verify(*(Path(p) for p in sys.argv[1:]))
