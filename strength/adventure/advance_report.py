"""Publish paired diagnostic records. No outcome from the future selects an arm."""

import ast
import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import advance_after as post
from . import advance_audit as audit
from . import advance_kennel as kennel
from . import advance_observe as follow
from . import advance_rest as rest
from . import advance_runs as run
from . import grid_policy as grid
from . import picket_report as prior
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/advance-20261221"
read = prior.read
CASES = run.earlier.early.LOCATIONS
SIDES = run.p.I.SIDES
HOST = ROOT / "docs/work-notes/base-class-trial/cards.py"


def basis():
    files = [
        HERE / ("advance_" + k)
        for k in (
            "runs.py",
            "window.mjs",
            "trail.js.inc",
            "after.py",
            "after.js.inc",
            "rest.py",
            "kennel.py",
            "guidance.js.inc",
            "audit.py",
            "observe.py",
            "report.py",
        )
    ]
    # Validate the original skill choices rather than inferring no training
    # from the 13 columns of the old combat data.
    text = HOST.read_text()
    table = next(
        n
        for n in ast.parse(text).body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SKILLS"
    )
    skills = ast.literal_eval(table.value)
    require(
        all("Animal" not in skills[k] for k in ("Wizard", "Cleric", "Warlock", "Rogue"))
        and 'if self.cls=="Ref":return False' in text
        and "return skill in SKILLS[self.cls].split()" in text,
        "review training",
    )
    return {
        str(p.relative_to(ROOT)): sha(p.read_bytes())
        for p in [
            *files,
            HOST,
            prior.PUBLIC / "evidence.json",
            prior.p.first.main.PUBLIC / "routes.csv.gz",
            HERE / "grid_policy.py",
            HERE / "margin_review.py",
        ]
    }


def choose(panel):
    groups = {g: {} for g in grid.MODES}
    for x in panel:
        mark = follow.at(x)
        require(mark[:2] not in groups[mark[2]], "duplicate")
        groups[mark[2]][mark[:2]] = x
    union = set.union(*(set(g) for g in groups.values()))
    return grid.choose(
        {k: {t: arms.get(t) for t in sorted(union)} for k, arms in groups.items()}, audit.battle.geometry
    )


def prepare(root, previous):
    stages = {
        "road": run.programmes(previous / "shade", root / "road"),
        "exit": post.programmes(root / "road", root / "exit"),
        "rest": rest.programmes(root / "exit", root / "rest"),
        "kennel": kennel.programmes(root / "exit", root / "kennel"),
    }
    for tag, data in stages.items():
        for v in data.values():
            verify_bundle(root / tag / "programs" / v, v)
    return stages


def identity(x):
    return x["case"], x["grid"], x["level"], x["seed"], x["side"]


def compile_rows(root, previous, first, parent):
    signals = audit.knowledge()
    raw = {}
    flags = {}
    roads = []
    protection = []
    secured = []
    calm = []

    def group(pool, name, qs):
        data = load(root / pool, name)
        require([x["q"] for x in data] == qs, "missing " + name)
        raw[name] = [len(data), digest(data)]
        if data and pool in ("road", "rest", "exit") and not name.startswith(("parley-", "screen-")):
            flags[name] = choose(data)
        return data

    m = run.p.first.public()
    for case, side in product(CASES, SIDES):
        suffix = case + "-" + side
        f = suffix + "-aid"
        base = load(first, f)
        require(m["raw"][f] == [len(base), digest(base)], "different first round")
        controls = {}
        for tag, plan in (
            ("open", "answer"),
            ("open", "stairs"),
            ("shade", "covered"),
            ("shade", "coveredSteps"),
        ):
            key = plan + "-" + suffix
            data = load(previous / tag, key)
            require(parent["cells"][key]["raw"] == [len(data), digest(data)], "different comparison")
            controls[plan] = data
        for arm in run.PLANS:
            series = group("road", arm + "-" + suffix, run.queries(arm, case, side))
            dark, bright = ("stairs", "coveredSteps") if arm == "steps" else ("answer", "covered")
            for x, y, h, b in zip(series, controls[dark], controls[bright], base, strict=True):
                q = x["q"]
                roads.append(audit.inspect(x, y, h, b, side, signals[side, q["grid"], q["level"], q["seed"]]))
            if arm == "ordinary":
                ordinary = {follow.at(x): x for x in series}
        replay = {}
        for branch in (*post.PLANS, *kennel.PLANS):
            qs = (
                post.select(root / "road", branch, case, side)
                if branch in post.PLANS
                else kennel.select(root / "road", case, side, branch)
            )
            replay[branch] = group("exit" if branch in post.PLANS else "kennel", branch + "-" + suffix, qs)
            if branch == "armor":
                continue
            for x in replay[branch]:
                r = follow.handoff(ordinary[follow.at(x)], x, side)
                (secured if branch == "screen" else calm).append(r)
        if side == "full":
            before = group("rest", "before-" + suffix, rest.select(root / "road", case))
            for a, b in zip(before, replay["armor"], strict=True):
                require(follow.at(a) == follow.at(b), "misaligned armor")
                protection.append(follow.mage(ordinary[follow.at(a)], a, b))
    return roads, protection, secured, calm, raw, flags


COUNTS = [
    "n",
    "told",
    "guide",
    "ready",
    "casts",
    "cost",
    "exposed",
    "control",
    "wolf",
    "out",
    "follow",
    "shot",
    "kill",
    "stillReleased",
    "lost",
    "rally",
    "open",
    "standing",
    "dead",
    "zero",
    "slots",
    "paidSpells",
    "heldOpen",
    "idleLight",
    "unlit",
    "covered",
]


def total(records):
    result = {
        k: sum(1 if k == "n" else int(r[k] is not None) if k == "exposed" else r[k] for r in records)
        for k in COUNTS
    }
    require(
        sum(result[k] for k in ("control", "wolf", "rally", "lost", "open")) == len(records),
        "open or lost rows",
    )
    return result


def tables(rows):
    summary = []
    pairs = []
    stats = Counter()
    for arm, case, g in product(run.PLANS, CASES, grid.MODES):
        key = {"plan": arm, "case": case, "grid": g}
        allrows = [r for r in rows if all(r[k] == v for k, v in key.items())]
        seats = {s: {(r["level"], r["seed"]): r for r in allrows if r["side"] == s} for s in SIDES}
        f, b = seats["full"], seats["ref"]
        common = sorted(f.keys() & b.keys())
        require(len(common) > 0 and len(allrows) == len(f) + len(b), "no overlap")
        for seat, data in (
            ("all", allrows),
            ("full", f.values()),
            ("ref", b.values()),
            ("fullPair", [f[t] for t in common]),
            ("refPair", [b[t] for t in common]),
        ):
            summary.append(key | {"seat": seat} | total(data))
        for label, level in [("all", 0), *product(run.p.I.BLOCKS, (1, 2))]:
            use = [k for k in common if not level or (f[k]["source"] == label and k[0] == level)]
            require(use and all(f[k]["source"] == b[k]["source"] for k in use), "missing block")
            r = key | {
                "source": label,
                "level": level,
                "n": len(use),
                "equalDrivers": sum(f[t]["driver"] == b[t]["driver"] for t in use),
            }
            for k in ("unlit", "ready", "control", "wolf", "dead", "open", "slots"):
                x, y = (sum(side[t][k] for t in use) for side in (f, b))
                r.update({k + "Full": x, k + "Ref": y, k + "Gap": x - y})
            a = r["controlFull"] - r["unlitFull"]
            c = r["controlRef"] - r["unlitRef"]
            r.update(fullChange=a, refChange=c, netChange=a - c, direction=classify((a, a), (c, c)))
            # 'steps' has its own unlit baseline at the foot of the stair.
            if level:
                stats[r["direction"]] += 1
            pairs.append(r)
    history = read(prior.PUBLIC / "history.csv") + [
        {"scope": "advance-window", "n": sum(stats.values()), **{k: stats[k] for k in LABELS}}
    ]
    return summary, pairs, history


def by_slot(rows):
    result = []
    for g, c, budget in product(grid.MODES, CASES, ("all", "one", "more")):
        group = [
            r
            for r in rows
            if r["grid"] == g
            and r["case"] == c
            and (budget == "all" or (r["afterSlots"] == 1) == (budget == "one"))
        ]
        for policy in ("hold", "pre", "post", "reserve"):
            # A prospective rule uses the observed balance before buying protection.
            # Both options are actual runs from the same party. Never inspect a result.
            variant = [
                ("post" if t["afterSlots"] >= 2 else "hold") if policy == "reserve" else policy for t in group
            ]
            values = {
                m: sum(r[v + "_" + m] for v, r in zip(variant, group, strict=True))
                for m in (
                    "held",
                    "released",
                    "dead",
                    "wizardDead",
                    "targeted",
                    "hit",
                    "shield",
                    "missiles",
                    "mmDown",
                    "spare",
                )
            }
            result.append(
                {
                    "case": c,
                    "grid": g,
                    "slots": budget,
                    "policy": policy,
                    "n": len(group),
                    "cast": sum(
                        v == "post" or v == "pre" and t["beforeCast"]
                        for v, t in zip(variant, group, strict=True)
                    ),
                    **values,
                }
            )
    return result


def write(first, previous, root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    parent = prior.public()
    sources = audit.sources()
    b = basis()
    codes = prepare(root, previous)
    roads, armor, screen, calm, raw, flags = compile_rows(root, previous, first, parent)
    main = run.p.I.j.parent.prior.primary(parent, flags)
    summary, paired, history = tables(roads)
    out.mkdir(exist_ok=True, parents=True)
    files = [
        save(out, k, batch, compress=compressed)
        for k, batch, compressed in (
            ("arrival", roads, True),
            ("summary", summary, False),
            ("paired", paired, False),
            ("history", history, False),
            ("armor", armor, True),
            ("slots", by_slot(armor), False),
            ("cover", screen, True),
            ("kennel", calm, False),
        )
    ]
    result = {
        "basis": b,
        "sources": sources,
        "programs": codes,
        "primary": main,
        "cells": raw,
        "geometry": flags,
        "files": files,
        "rankEligible": False,
        "scoresWritten": False,
    }
    (out / "evidence.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(main, [(k, n) for k, n, h in files], flush=True)
    public(out)


def public(out=PUBLIC):
    parent = prior.public()
    m = json.loads((out / "evidence.json").read_text())
    expected = {
        "arrival.csv.gz": 4536,
        "summary.csv": 120,
        "paired.csv": 120,
        "history.csv": len(read(prior.PUBLIC / "history.csv")) + 1,
        "armor.csv.gz": 344,
        "slots.csv": 48,
        "cover.csv.gz": 339,
        "kennel.csv": 100,
    }
    keys = {
        f"{a}-{c}-{s}"
        for a, c, s in [
            *run.batches(),
            *post.batches(),
            *product(kennel.PLANS, CASES, SIDES),
            *product(("before",), CASES, ("full",)),
        ]
    }
    tested = {
        k
        for k in keys
        if k.split("-")[0] in (*run.PLANS, "armor", "before")
        and not (k.startswith("armor-") and k.endswith("-ref"))
    }
    require(
        set(m["cells"]) == keys
        and set(m["geometry"]) == tested
        and m["sources"] == audit.sources()
        and m["basis"] == basis()
        and not m["rankEligible"]
        and not m["scoresWritten"]
        and all(
            g["primary"] == ("alternating" if g["quarantined"] else "square")
            and "alternating" not in g["quarantined"]
            for g in m["geometry"].values()
        )
        and m["primary"] == run.p.I.j.parent.prior.primary(parent, m["geometry"])
        and len(m["files"]) == len(expected)
        and {f: n for f, n, _ in m["files"]} == expected,
        "unverified arrival",
    )
    for name, n, h in m["files"]:
        require(sha((out / name).read_bytes()) == h and len(read(out / name)) == n, "changed data " + name)
    return m


if __name__ == "__main__":
    write(*(Path(t) for t in sys.argv[1:5]))
