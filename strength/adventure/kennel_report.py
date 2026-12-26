"""Retain the full enrollment and conditional wolf checks in separate tables."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy as grid
from . import kennel_audit as audit
from . import kennel_calm as soothe
from . import kennel_clock as clock
from . import kennel_exact as ex
from . import kennel_geometry as spatial
from . import kennel_runs as scene
from . import kennel_vacant as life
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

prior = scene.report
read = prior.read
PUBLIC = ROOT / "docs/work-notes/kennel-20261222"
I = scene.p.I
CASES = scene.before.earlier.early.LOCATIONS


def proof():
    names = (
        "runs.py",
        "exact.py",
        "audit.py",
        "clock.py",
        "calm.py",
        "geometry.py",
        "report.py",
        "vacant.py",
        "rules.mjs",
        "watch.js.inc",
        "bite.js.inc",
    )
    files = (
        [scene.HERE / ("kennel_" + s) for s in names]
        + [scene.HERE / x for x in ("picket_audit.py", "grid_policy.py", "margin_review.py")]
        + [prior.PUBLIC / "evidence.json"]
    )
    return {f.name: sha(f.read_bytes()) for f in files}


def signature(x, side):
    q = x["q"]
    return {
        "arm": q["kennel"],
        "side": side,
        "case": q["posture"],
        "level": q["level"],
        "seed": q["seed"],
        "grid": q["grid"],
        "driver": q["driver"],
    }


def measure(y, x, side):
    w = x["contact"]
    p = ex.pack(x)
    o = ex.op(x)
    a = p["alarm"]
    b = p["arrival"]
    L = o["log"]
    free = [r for r in L if r["type"] == "free"]
    first = [r for r in L if r["type"] == "release"]
    chain = [r for r in free if r["why"] == "chains"]
    attacks = [r for r in L if r["type"] == "bite"]
    goad = p["provoked"]
    target = p["brave"]
    cue = next((e["at"] for e in L if e["type"] == "warn" and e["why"] == "chains"), None)
    before = int(ex.op(y)["stop"] == "first-wolf")
    awake = sum(t["hp"] > 0 for t in o["end"]["players"])
    return signature(x, side) | {
        "entry": w["at"],
        "run": o["runner"][0]["at"],
        "oldRelease": before,
        "stop": o["stop"] or "open",
        "end": o.get("stopAt", x["now"]),
        "clock": x["now"],
        "control": int(o["stop"] == "controlled"),
        "open": int(not o["stop"]),
        "back": int(o["stop"] == "back"),
        "down": int(o["stop"] == "down"),
        "operator": first[0]["id"] if first else "",
        "keeper": goad["victim"] if goad else "",
        "provoked": int(bool(goad)),
        "goadAt": goad["at"] if goad else None,
        "sign": cue,
        "pulls": p["checks"],
        "bent": int(p["loose"]),
        "breaks": int(bool(chain)),
        "extraBreak": int(bool(chain) and not first),
        "joint": int(bool(chain) and bool(first)),
        "free": int(bool(free)),
        "freed": len(free),
        "hand": len(first),
        "chains": len(chain),
        "firstFree": free[0]["at"] if free else None,
        "lastFree": free[-1]["at"] if free else None,
        "clearLine": int(any(e.get("why") in ("after-shot", "break-line") for e in L)),
        "passed": int(any(e["type"] == "caution" and e["relay"] for e in L)),
        "retask": int(any(e["type"] == "retask" for e in L)),
        "calm": int(bool(target)),
        "handler": target["id"] if target else "",
        "quell": int(p["quell"]),
        "fight": int(bool(a)),
        "startBy": a["id"] if a else "",
        "startTarget": a["target"] if a else "",
        "combatAt": a["at"] if a else None,
        "investigate": b["at"] if b else None,
        "called": b["count"] if b else 0,
        "wolfAlive": sum(e["hp"] > 0 for e in p["end"]),
        "guardAlive": sum(t["hp"] > 0 for t in o["end"]["enemies"]),
        "bites": sum(not e["goblin"] for e in attacks),
        "hits": sum(e["hit"] and not e["goblin"] for e in attacks),
        "guardHits": sum(e["hit"] and e["goblin"] for e in attacks),
        "guardKilled": sum(e["goblin"] and not e["after"] for e in attacks),
        "awake": awake,
        "dead": sum(e["dead"] for e in o["end"]["players"]),
        "nobody": int(not awake),
        "spent": sum(row[3] for row in x["spent"]),
        "trace": digest(x),
    }


def geometry(values):
    groups = {mode: {} for mode in grid.MODES}
    for x in values:
        q = x["q"]
        ident = (q["posture"], q["level"], q["seed"], ",".join(map(str, q.get("forced", []))))
        require(ident not in groups[q["grid"]], "duplicate trajectory")
        groups[q["grid"]][ident] = x
    if not values:
        return None
    union = set.union(*(set(g) for g in groups.values()))
    return grid.choose({k: {i: g.get(i) for i in sorted(union)} for k, g in groups.items()}, spatial.geometry)


def prefix(x, step):
    events = ex.op(x)["log"]
    stop = next(i for i, r in enumerate(events) if r["type"] == "chain" and r["step"] == step)
    return events[:stop]


def normal(l):
    return [
        {k: v for k, v in e.items() if k not in ("pass", "die", "loose", "dc")} if e["type"] == "chain" else e
        for e in l
    ]


def collect(home, root):
    parent = prior.public()
    main = root / "watch"
    codes = scene.programmes(home, main)
    require(codes == load(main, "links"), "unseen program")
    late = clock.programmes(main, root / "clock")
    vacancies = life.binding(main, root / "life")
    takes = load(root / "life", "life")
    require(takes["versions"] == vacancies, "different observer")
    for folder, bundles in ((main, codes), (root / "clock", late), (root / "life", vacancies)):
        for address in bundles.values():
            verify_bundle(folder / "programs" / address, address)
    masks = {}
    groups = {}
    inputs = {}

    raw = []
    traces = []
    deaths = []
    bands = []
    calming = soothe.binding(main, root / "calm")
    for version in calming.values():
        verify_bundle(root / "calm" / "programs" / version, version)
    extended = {}
    for side in I.SIDES:
        a = clock.originals(root / "exact", side)
        b = load(root / "clock", side)
        for x, y in zip(a, b, strict=True):
            clock.proof(x, y)
            extended[digest(x)] = y

    def add(name, data):
        groups[name] = [len(data), digest(data)]
        mask = geometry(data)
        if mask:
            masks[name] = mask

    for arm, c, s in scene.groups():
        key = f"{arm}-{c}-{s}"
        earlier = scene.previous(arm)
        token = earlier, c, s
        if token not in inputs:
            allrows = scene.inputs(home, parent, arm, c, s)
            inputs[token] = {ex.who(r["q"]): r for r in allrows if ex.op(r)["runner"]}
        baseline = inputs[token]
        cohort = load(main, key)
        require([x["q"] for x in cohort] == scene.queries(baseline.values(), arm), "unmatched continuation")
        checked = []
        for x in cohort:
            y = baseline[ex.who(x["q"])]
            audit.verify(y, x)
            row = measure(y, x, s)
            raw.append(row)
            if life.affected([x]):
                observed = takes["rows"][row["trace"]]
                for person, event in life.check(x, observed).items():
                    deaths.append(signature(x, s) | {"person": person, **event, "trace": digest(observed)})
                checked.append(observed)
            else:
                checked.append(x)
        add(key, checked)
        if arm == "placate":
            other = load(root / "calm", key)
            for a, b in zip(soothe.candidates(cohort), other, strict=True):
                prob = soothe.verify(a, b, s)
                y = baseline[ex.who(b["q"])]
                audit.verify(y, b)
                for x in (a, b):
                    verdict = ex.pack(x)["quell"]
                    values = measure(y, x, s)
                    values.update(
                        hypothetical=int(x is b),
                        chance=str(prob if verdict else 1 - prob),
                        bonus=ex.pack(x)["brave"]["mod"],
                        atCheck=ex.pack(x)["brave"]["at"],
                    )
                    bands.append(values)
            add("calm-" + c + "-" + s, other)
        if arm in ex.ARMS:
            traces.append((arm, c, s, cohort))
    require(
        len(takes["rows"])
        == len({tuple(r[k] for k in ("arm", "case", "side", "level", "grid", "seed")) for r in deaths}),
        "death cohort",
    )
    weighted = []
    late_count = 0
    for arm, s in product(ex.ARMS, I.SIDES):
        pool = {(case, seat): data for label, case, seat, data in traces if label == arm and seat == s}

        def get(tag, qs, label=arm, side=s):
            return load(root / "exact", ex.key(label, side, tag))

        starters, branches, weights = ex.stages(pool, arm, s, get)
        used = []
        for (k, path), r in branches.items():
            rerun = clock.late(r)
            x = extended[digest(r)] if rerun else r
            late_count += int(rerun)
            y = inputs["ordinary", k[0], s][k]
            audit.verify(y, x)
            require(ex.pack(x)["provoked"] == ex.pack(starters[k])["provoked"], "conditioned before stimulus")
            if path:
                predecessor = branches[k, path[:-1]]
                require(
                    prefix(predecessor, path[-1]) == prefix(x, path[-1]),
                    "treatment affected an earlier choice",
                )
                if len(path) == 1 and arm != "loose":
                    require(
                        normal(ex.op(predecessor)["log"]) == normal(ex.op(x)["log"]),
                        "players read hidden progress",
                    )
            row = measure(y, x, s)
            row.update(path="/".join(map(str, path)), weight=str(weights[k, path]), extended=int(rerun))
            weighted.append(row)
            used.append(x)
        add("tree-" + arm + "-" + s, used)
    require(late_count == len(extended), "missed investigation")
    return (
        raw,
        weighted,
        deaths,
        bands,
        {
            "primary": I.j.parent.prior.primary(parent, masks),
            "programs": {"watch": codes, "clock": late, "life": vacancies, "calm": calming},
            "cells": groups,
            "geometry": masks,
        },
    )


FIELDS = (
    "control",
    "open",
    "back",
    "down",
    "provoked",
    "pulls",
    "bent",
    "breaks",
    "extraBreak",
    "joint",
    "free",
    "freed",
    "hand",
    "chains",
    "clearLine",
    "passed",
    "retask",
    "calm",
    "quell",
    "fight",
    "called",
    "bites",
    "hits",
    "guardHits",
    "guardKilled",
    "awake",
    "dead",
    "nobody",
    "spent",
)


def subject(r):
    return r["case"], r["side"], r["level"], r["seed"], r["grid"]


def count(table, label):
    return {"arm": label, "n": len(table), **{k: sum(t[k] for t in table) for k in FIELDS}}


def totals(raw, tree):
    buckets = defaultdict(list)
    by = {}
    for r in raw:
        k = subject(r)
        by[r["arm"], k] = r
        buckets[r["arm"], r["grid"]].append(r)
    require(len(by) == len(raw), "double counted")
    rows = []
    for label, g in product(scene.PLANS, grid.MODES):
        for c in (*CASES, "both"):
            for s in (*I.SIDES, "both"):
                sample = [
                    t for t in buckets[label, g] if c in ("both", t["case"]) and s in ("both", t["side"])
                ]
                rows.append(count(sample, label) | {"grid": g, "case": c, "side": s})
    expected = []
    sums = Counter()
    totals = Counter()
    for r in tree:
        k = subject(r)
        label = r["arm"]
        weight = F(r["weight"])
        sums[label, k] += weight
        baseline = by["ordinary", k]
        for value in FIELDS:
            totals[label, k, value] += weight * r[value]
        totals[label, k, "new"] += weight * int(r["free"] and not baseline["free"])
        totals[label, k, "already"] += weight * int(r["breaks"] and baseline["free"])
    for label, g in product((*ex.ARMS, "keeperA", "keeperB"), grid.MODES):
        vals = Counter()
        cohort = buckets[label, g]
        for r in cohort:
            key = subject(r)
            donor = "bond" if label in ("keeperA", "keeperB") else label
            if r["provoked"]:
                require(sums[donor, key] == 1 and by[donor, key]["keeper"] == r["keeper"], "wrong victim")
                if donor != label:
                    require(all(by[donor, key][n] == r[n] for n in FIELDS), "unmatched caretaker")
                for f in (*FIELDS, "new", "already"):
                    vals[f] += totals[donor, key, f]
            else:
                vals.update({f: r[f] for f in FIELDS})
        expected.append(
            {
                "arm": label,
                "grid": g,
                "n": len(cohort),
                **{n: str(vals[n]) for n in (*FIELDS, "new", "already")},
            }
        )
    return rows, expected


def pairs(raw):
    earlier = read(prior.PUBLIC / "arrival.csv.gz")
    anchors = {}
    for r in earlier:
        if r["plan"] in ("ordinary", "steps", "habit"):
            anchors[r["plan"], r["grid"], r["case"], r["side"], int(r["level"]), int(r["seed"])] = r
    updated = {(t["arm"], t["grid"], t["case"], t["side"], t["level"], t["seed"]): t for t in raw}
    result = []
    counts = Counter()
    for label, g, c in product(scene.PLANS, grid.MODES, CASES):
        joined = []
        base = scene.previous(label)
        seats = []
        for s in I.SIDES:
            sub = {}
            for (p, grid0, c0, seat, level, seed), r in anchors.items():
                if (p, grid0, c0, seat) != (base, g, c, s):
                    continue
                item = updated.get((label, g, c, s, level, seed))
                require(bool(int(r["out"])) == bool(item), "missing flight")
                prev = int(r["control"])
                sub[level, seed] = (
                    prev,
                    item["control"] if item else prev,
                    item["fight"] if item else 0,
                    r["source"],
                    r["driver"],
                )
            seats.append(sub)
        f, b = seats
        for source, level in [("all", 0), *product(I.BLOCKS, (1, 2))]:
            keys = [
                k for k in sorted(f.keys() & b.keys()) if not level or k[0] == level and f[k][3] == source
            ]
            require(keys, "empty intersection")
            a = {
                "arm": label,
                "case": c,
                "grid": g,
                "source": source,
                "level": level,
                "n": len(keys),
                "sameDriver": sum(f[k][4] == b[k][4] for k in keys),
            }
            for j, field in enumerate(("old", "control", "fight")):
                x, y = (sum(v[k][j] for k in keys) for v in seats)
                a.update({field + "Full": x, field + "Ref": y, field + "Gap": x - y})
            x, y = a["controlFull"] - a["oldFull"], a["controlRef"] - a["oldRef"]
            a.update(fullChange=x, refChange=y, gapChange=x - y, direction=classify((x, x), (y, y)))
            if level:
                counts[a["direction"]] += 1
            joined.append(a)
        result.extend(joined)
    return result, read(prior.PUBLIC / "history.csv") + [
        {"scope": "kennel-follow", "n": sum(counts.values()), **{k: counts[k] for k in LABELS}}
    ]


def funding(raw):
    # An upper bound on people: not evidence that anyone has a short enough
    # path or has received a signal. Do not debit two rooms for the same body.
    out = []
    for row in raw:
        if row["arm"] != "ordinary" or not row["fight"]:
            continue
        n = row["called"]
        require(1 <= n <= 4, "unbound visitor count")
        out.append(
            {
                k: row[k]
                for k in (
                    "side",
                    "case",
                    "level",
                    "grid",
                    "seed",
                    "driver",
                    "combatAt",
                    "investigate",
                    "called",
                    "awake",
                    "wolfAlive",
                )
            }
            | {
                "fromH6Remaining": 5 - n,
                "fromH7Missing": max(0, n - 3),
                "fromH7CanRemain": max(0, 3 - n),
                "fromH8Missing": max(0, n - 2),
                "fromH8CanRemain": max(0, 2 - n),
                "twoLeadersHeld": 2,
                "trace": row["trace"],
            }
        )
    return out


def publish(home, root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external output only")
    raw, weighted, deaths, bands, meta = collect(home, root)
    summary, estimates = totals(raw, weighted)
    paired, history = pairs(raw)
    out.mkdir(exist_ok=True, parents=True)
    files = [
        save(out, name, values, compress=zipfile)
        for name, values, zipfile in (
            ("contact", raw, True),
            ("tree", weighted, True),
            ("vacancies", deaths, False),
            ("attempts", bands, False),
            ("visitors", funding(raw), False),
            ("summary", summary, False),
            ("expected", estimates, False),
            ("paired", paired, False),
            ("history", history, False),
        )
    ]
    meta.update(files=files, sources=audit.sources(), basis=proof(), rankEligible=False, scoresWritten=False)
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(meta["primary"], [(f, n) for f, n, h in files], flush=True)
    public(out)


def public(out=PUBLIC):
    parent = prior.public()
    m = json.loads((out / "evidence.json").read_text())
    names = {f"{a}-{c}-{s}" for a, c, s in scene.groups()} | {
        f"tree-{a}-{s}" for a, s in product(ex.ARMS, I.SIDES)
    }
    names.update(f"calm-{c}-{s}" for c, s in product(CASES, I.SIDES))
    require(
        set(m["cells"]) == names
        and set(m["geometry"]) == names
        and m["sources"] == audit.sources()
        and m["basis"] == proof()
        and not m["rankEligible"]
        and not m["scoresWritten"]
        and all(
            v["primary"] == ("alternating" if v["quarantined"] else "square")
            and "alternating" not in v["quarantined"]
            for v in m["geometry"].values()
        )
        and m["primary"] == I.j.parent.prior.primary(parent, m["geometry"]),
        "changed source or basis",
    )
    expected = {
        "contact.csv.gz": 1264,
        "tree.csv.gz": 834,
        "vacancies.csv": 19,
        "attempts.csv": 58,
        "visitors.csv": 54,
        "summary.csv": 288,
        "expected.csv": 16,
        "paired.csv": 320,
        "history.csv": len(read(prior.PUBLIC / "history.csv")) + 1,
    }
    require(len(m["files"]) == len(expected) and {f: n for f, n, h in m["files"]} == expected, "missing item")
    for f, n, h in m["files"]:
        require(sha((out / f).read_bytes()) == h and len(read(out / f)) == n, "stale " + f)
    return m


if __name__ == "__main__":
    publish(*(Path(t) for t in sys.argv[1:4]))
