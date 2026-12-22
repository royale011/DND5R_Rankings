"""Locate a distance effect. These mixed-map diagnostics never enter the score."""

import json
import sys
from itertools import pairwise
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import responder_exact as exact
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

run = exact.west.run


def binding(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, code in load(root / "aid", "links").items():
        files = opened(root / "aid" / "programs" / code)
        name = "adventure/ambush_turns.mjs"
        script = files[name].decode()
        body = script[
            script.index("  function chamber(") : script.index("  const adapter={id:'ambush-source'")
        ]
        require(body.count("deal.grid") == 7, "changed grid boundary")
        revised = body.replace("deal.grid", "measuring").replace(
            "    need(zone===which",
            "    const measuring=which==='h8'?deal.probe:deal.grid;\n    need(zone===which",
        )
        run.k.p.I.trial.ed.change(files, name, [(body, revised)])
        run.k.p.I.trial.ed.change(
            files,
            "adventure/well_practice.mjs",
            [
                (
                    "  return {q,west:",
                    """  const debug={entry:branch?.log?.find(r=>r.type==='contact'&&r.room==='h8'),
    actions:audit.filter(r=>r.detail?.room==='h8').map(r=>r.detail)};
  return {q,debug,west:""",
                )
            ],
        )
        codes[k] = seal(folder, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "new chamber")
    return codes


def tasks(root):
    for c in run.CASES:
        starts = {s: exact.prior(root, f"base-{c}-{s}") for s in run.SIDES}
        matched = set.intersection(
            *(
                {(x["q"]["level"], x["q"]["seed"]) for x in starts[s] if x["q"]["grid"] == m}
                for s in run.SIDES
                for m in grid_policy.MODES
            )
        )
        require(len(matched) == 53, "changed common enrollment")
        for s in run.SIDES:
            for lv in (0,) if s == "full" else (1, 2):
                selected = [
                    x
                    for x in starts[s]
                    if (not lv or x["q"]["level"] == lv)
                    and (x["q"]["level"], x["q"]["seed"]) in matched
                    and x.get("chief") == "shaft"
                ]
                yield f"{c}-{s}-{lv}", str(lv or "main"), s, selected


def play(root, n):
    require(1 <= n <= 16, "physical")
    out = root / "probe8"
    codes = binding(root, out)
    for tag, version, s, inputs in tasks(root):
        code = codes[version]
        folder = out / "programs" / code
        verify_bundle(folder, code)
        qs = [dict(x["q"], probe=mode) for x in inputs for mode in grid_policy.MODES]
        if not (out / (tag + ".gz")).exists():
            data = exact.run_block(folder, qs, n)
            record(out, tag, data)
        data = load(out, tag)
        require(qs == [x["q"] for x in data], "missing chamber")
        print(tag, len(data), sum(x["delivered"] for x in data), digest(data), flush=True)
        verify_bundle(folder, code)


def path_check(mode, floor, steps):
    checked = 0
    for e in steps:
        if e["action"] not in ("inner-move", "emerge"):
            continue
        diag = cost = 0
        for (x, y), (u, v) in pairwise(e["path"]):
            grid_policy.consistent(
                (x, y) in floor and (u, v) in floor and max(abs(x - u), abs(y - v)) == 1, "chamber step"
            )
            if x != u and y != v:
                diag += 1
                grid_policy.consistent((x, v) in floor and (u, y) in floor, "chamber corner")
                if mode == "alternating" and diag % 2 == 0:
                    cost += 5
            cost += 5
        grid_policy.consistent(cost + e.get("debt", 0) == e["feet"], "chamber payment")
        if e["action"] == "inner-move":
            grid_policy.consistent(cost <= e["budget"], "monster speed")
        checked += 1
    return checked


def checks(root):
    out = root / "probe8"
    versions = binding(root, out)
    summary = {}
    rows = []
    for tag, version, s, original in tasks(root):
        h = versions[version]
        folder = out / "programs" / h
        verify_bundle(folder, h)
        floor = {
            tuple(p)
            for p in json.loads((folder / "adventure/ambush-binding.json").read_text())["floor"]["h8"]
        }
        data = load(out, tag)
        summary[tag] = [len(data), digest(data)]
        for x, a, b in zip(original, data[::2], data[1::2], strict=True):
            q = x["q"]
            match = a if q["grid"] == "square" else b
            require(
                set(match) == set(x) | {"debug"} and all(match[k] == v for k, v in x.items() if k != "q"),
                "did not reproduce real ruler",
            )
            entry = a["debug"]["entry"]
            trace = a["debug"]["actions"]
            other = b["debug"]["actions"]
            require(
                entry == b["debug"]["entry"]
                and trace[0] == other[0]
                and all(
                    a[k] == b[k]
                    for k in ("contact", "exit", "meeting", "west", "h6", "cargo", "opponents", "spent")
                )
                and [v for v in trace if v["action"] == "inner-initiative"]
                == [v for v in other if v["action"] == "inner-initiative"],
                "different before chamber",
            )
            i = next((j for j, (u, v) in enumerate(zip(trace, other)) if u != v), None)
            for mode, y in zip(grid_policy.MODES, (a, b), strict=True):
                require(y["q"] == dict(q, probe=mode), "different diagnostic")
                exact.check.outcomes(y)
                steps = y["debug"]["actions"]
                count = path_check(mode, floor, steps)
                e = steps[i] if i is not None else {}
                rows.append(
                    {
                        "case": q["posture"],
                        "side": s,
                        "level": q["level"],
                        "seed": q["seed"],
                        "before": q["grid"],
                        "chamber": mode,
                        "matched": int(q["grid"] == mode),
                        "entry": digest(entry),
                        "count": count,
                        "first": e.get("action"),
                        "round": e.get("round"),
                        "actor": e.get("id"),
                        "path": json.dumps(e.get("path"), separators=(",", ":")) if e.get("path") else "",
                        "feet": e.get("feet"),
                        "end": y["parley"],
                        "delivered": int(y["delivered"]),
                        "deaths": sum(t[2] for t in y["crew"]),
                        "prior": sum(t[1] for t in entry["group"]),
                        "subject": int(y["crew"][0][2]),
                        "original": digest(x),
                        "trace": digest(y),
                    }
                )
    return rows, {"programs": versions, "checks": summary}


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
