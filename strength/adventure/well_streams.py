"""Trace where matching pre-H8 stream positions refer to different actions."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import well_address as runtime
from . import well_audit as audit
from . import well_repeat as sample
from . import well_results as main
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .grid_policy import MODES, choose
from .live_pilot import sha
from .margin_review import classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent


def check_draws(x, mode):
    streams = {}
    last = {}
    counts = Counter()
    groups = {}
    seed = x["q"]["seed"]
    for (
        pool,
        index,
        before,
        after,
        prior,
        value,
        area,
        round_,
        actor,
        what,
        target,
        part,
        sides,
        ordinal,
    ) in x["addressed"]:
        require(
            before == last.get(pool, before) and index == len(streams.get(pool, {})) + 1, "unobserved die"
        )
        require(1 <= prior <= sides and 1 <= value <= sides, "invalid die")
        last[pool] = after
        key = area, round_, actor, what, target, part, sides
        counts[key] += 1
        require(counts[key] == ordinal, "cross-action counter")
        event = (*key, ordinal)
        fixed = mode == "observe" or (mode == "fixedInit" and what == "initiative" and area == "road")
        require(value == (prior if fixed else roll(seed, sides, "one-a", *event)), "unearned die")
        require(event not in groups, "ambiguous event")
        streams.setdefault(pool, {})[index] = (event, before, value)
        groups[event] = value
    require(streams.keys() == {"shared", *audit.IDS}, "missing initiative")
    return streams, groups


def paired(x, y, mode):
    require(x["q"] == dict(y["q"], guard="day", fall=True), "mismatched opening")
    a, l = check_draws(x, mode)
    b, r = check_draws(y, mode)
    after = Counter()
    for pool in a:
        for n in a[pool].keys() & b[pool].keys():
            u, v = a[pool][n], b[pool][n]
            require(u[1] == v[1], "unpaired baseline generator")
            after["common"] += 1
            if u[0] != v[0]:
                after["other"] += 1
                after["world" if pool == "shared" else "personal"] += 1
                if u[0][0] != v[0][0]:
                    after["differentRoom"] += 1
                if u[0][2] != v[0][2]:
                    after["differentActor"] += 1
                if u[0][3] != v[0][3]:
                    after["differentAction"] += 1
                if u[0][4] != v[0][4]:
                    after["differentTarget"] += 1
                if u[0][-2] != v[0][-2]:
                    after["differentSides"] += 1
    overlap = l.keys() & r.keys()
    diff = sum(l[k] != r[k] for k in overlap)
    require(mode == "observe" or diff == 0, "same address, different roll")
    return {
        "positions": after["common"],
        "mismatch": after["other"],
        "shared": after["world"],
        "seat": after["personal"],
        "areaChanged": after["differentRoom"],
        "actorChanged": after["differentActor"],
        "actionChanged": after["differentAction"],
        "targetChanged": after["differentTarget"],
        "sidesChanged": after["differentSides"],
        "sameQuestion": len(overlap),
        "differentValue": diff,
    }


def origin(root, after, side):
    a = load(root, side + "-open")
    b = load(after, side + "-exit")
    replacements = {sample.address(t["q"]): t for t in b}
    return [replacements.get(sample.address(x["q"]), x) for x in a]


def basis():
    return {
        n: sha((HERE / n).read_bytes())
        for n in (
            "well_address.py",
            "well_dice.mjs",
            "well_streams.py",
            "well_audit.py",
            "crag_trial.mjs",
            "outpost_gate.mjs",
        )
    }


def aggregate(rows, repeat=False):
    out = []
    for meth in runtime.MODES:
        for grid in MODES:
            for level in (1, 2):
                for part in ("all", "c", "d") if repeat else ("all", "a", "b"):
                    subset = [
                        t
                        for t in rows
                        if t["mode"] == meth
                        and t["grid"] == grid
                        and t["level"] == level
                        and part in ("all", t["part"])
                    ]
                    n = len(subset)
                    require(
                        n == (2 if part == "all" else 1) * (sample.COUNT if repeat else 48), "unpaired front"
                    )
                    summary = {"grid": grid, "level": level, "part": part, "mode": meth, "n": n}
                    for k in subset[0]:
                        if k not in ("seed", "part", "mode", "level", "grid"):
                            summary[k] = sum(r[k] for r in subset)
                    summary["affected"] = sum(bool(t["mismatch"]) for t in subset)
                    summary["net"] = summary["full"] - summary["ref"]
                    out.append(summary)
    return out


def build(root, after, raw, out, repeat=False):
    prefix = "repeat-" if repeat else ""
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, after, raw, out)), "external only"
    )
    manifest = load(raw, "links")
    previous = load(after, "links")
    with tempfile.TemporaryDirectory(dir=raw) as tmp:
        for name in ("main", "1", "2"):
            f = raw / "programs" / manifest[name]
            verify_bundle(f, f.name)
            check = runtime.build(Path(tmp), after / "programs" / previous[name])
            require(f.name == check.name, "changed trace program")
    old = {side: load(root, side + "-exit") if repeat else origin(root, after, side) for side in main.SIDES}
    rawhash = {}
    measures = {}
    records = []
    front = {}
    original = {}
    for mode in runtime.MODES:
        roles = {}
        for side in main.SIDES:
            tag = side + "-" + mode
            trials = roles[side] = load(raw, tag)
            rawhash[tag] = digest(trials)
            require(
                [t["q"] for t in trials] == (sample.cases("exit", side) if repeat else follow_cases(side)),
                "wrong cases",
            )
            projection = {k: {} for k in MODES}
            for row, prior in zip(trials, old[side], strict=True):
                if mode == "observe":
                    require(
                        main.unchanged({k: v for k, v in row.items() if k != "addressed"}, prior),
                        "logging changed original",
                    )
                projection[row["q"]["grid"]][row["q"]["level"], row["q"]["seed"]] = row
            measures[tag] = choose(projection, audit.surface)
        for a, b in zip(roles["full"], roles["ref"], strict=True):
            q = a["q"]
            meta = {k: q[k] for k in ("seed", "level", "grid")}
            item = {**meta, "part": main.panel(q["seed"]), "mode": mode, **paired(a, b, mode)}
            for k, x in (("full", a), ("ref", b)):
                result, _ = audit.inspect(x, k, mode)
                item[k] = result["delivered"]
                item[k + "Reply"] = int(x["answered"])
                for name in ("entered", "contact", "falls", "safe", "dead", "open"):
                    item[k + name] = result[name]
                pos = (sample.address(q), k)
                if mode == "observe":
                    front[pos] = x["first"]
                if mode == "fixedInit":
                    require(
                        [r for r in x["addressed"] if r[6] == "road" and r[9] == "initiative"]
                        == [r for r in original[pos] if r[6] == "road" and r[9] == "initiative"],
                        "wrong front initiative",
                    )
                item[k + "OpeningChanged"] = int(front[pos] != x["first"])
                if mode == "observe":
                    original[pos] = x["addressed"]
            records.append(item)
    totals = aggregate(records, repeat)
    shifts = []
    for x in totals:
        if x["mode"] == "observe":
            continue
        initial = next(
            r
            for r in totals
            if r["mode"] == "observe" and all(r[k] == x[k] for k in ("grid", "level", "part"))
        )
        a, b = [x[k] - initial[k] for k in main.SIDES]
        bounds = [
            (x[k] - initial[k] - initial[k + "open"], x[k] - initial[k] + x[k + "open"]) for k in main.SIDES
        ]
        shifts.append(
            {
                **{k: x[k] for k in ("grid", "level", "part", "mode", "n")},
                "full": a,
                "ref": b,
                "net": a - b,
                "direction": classify((a, a), (b, b)),
                "withOpen": classify(*bounds),
            }
        )
    out.mkdir()
    info = {
        "rankEligible": False,
        "repeat": repeat,
        "links": manifest,
        "basis": basis(),
        "hashes": rawhash,
        "geometry": measures,
        "files": [
            save(out, prefix + "rolls", records, compress=True),
            save(out, prefix + "stream", totals),
            save(out, prefix + "difference", shifts),
        ],
    }
    (out / (prefix + "dice.json")).write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out, repeat)


def follow_cases(side):
    return runtime.follow.questions("exit", side)


def public(folder=main.PUBLIC, repeat=False):
    prefix = "repeat-" if repeat else ""
    info = json.loads((folder / (prefix + "dice.json")).read_bytes())
    require(info["repeat"] == repeat, "different cohort")
    require(
        info["basis"] == basis()
        and not info["rankEligible"]
        and info["hashes"].keys()
        == info["geometry"].keys()
        == {s + "-" + k for s in main.SIDES for k in runtime.MODES},
        "wrong stream evidence",
    )
    require(
        {k: n for k, n, _ in info["files"]}
        == {
            prefix + "stream.csv": 36,
            prefix + "difference.csv": 24,
            prefix + "rolls.csv.gz": 24 * (sample.COUNT if repeat else 48),
        },
        "wrong streams",
    )
    for k, n, h in info["files"]:
        p = folder / k
        require(h == sha(p.read_bytes()) and len(main.lane_results.initial.old.read(p)) == n, "stale " + k)
    return info


if __name__ == "__main__":
    build(*(Path(t) for t in sys.argv[1:5]), repeat=sys.argv[5:] == ["--repeat"])
