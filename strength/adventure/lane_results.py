"""Compare confirmed outcomes only on matched openings. Keep costs, interruptions and open bounds."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import lane_audit as audit
from . import lane_clock as clock
from . import lane_edition as builder
from . import lane_runs as runs
from . import lip_results as earlier
from . import shaft_results as initial
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lane-20261221"
TESTS = (*runs.TESTS, *clock.SCENARIOS)
COSTS = (
    "terms",
    "enter",
    "dead",
    "seatDead",
    "returnedSlot",
    "returnedAllies",
    "liveOpen",
    "acted",
    "stuck",
    "separated",
    "delivered",
    "involved",
    "attackDay",
    "help",
    "rival",
    "shield",
    "feather",
    *audit.COUNTS,
)
CHANGES = (
    ("base", "old"),
    ("old", "watch"),
    ("watch", "normal"),
    ("watch", "careful"),
    ("watch", "push"),
    ("watch", "leave"),
    ("watch", "cover"),
    ("watch", "sign"),
    ("watch", "turn"),
    ("normal", "turn"),
    ("cover", "turn"),
    ("sign", "turn"),
    ("early", "late"),
    ("early", "second"),
    ("late", "last"),
    ("second", "last"),
    ("sign-early", "sign-late"),
    ("normal", "grip"),
    ("normal", "quick"),
)


def basis():
    files = [
        HERE / name
        for name in (
            "lane_audit.py",
            "lane_clock.py",
            "lane_edition.py",
            "lane_results.py",
            "lane_combat.js.inc",
            "lane_rules.mjs",
            "lane_runs.py",
            "lane_sources.json",
            "crag_trial.mjs",
        )
    ]
    return {
        str(f.relative_to(ROOT)): sha(f.read_bytes())
        for f in [
            *files,
            initial.PUBLIC / "audit.json",
            initial.PUBLIC / "landing.json",
            initial.PUBLIC / "history.csv",
        ]
    }


def question(tag, side):
    if tag in clock.SCENARIOS:
        return clock.cases(tag, side)
    return runs.questions(tag, side)


def contrast(records):
    totals = []
    pairs = []
    effects = []
    for lv in (1, 2):
        for ruler in grid_policy.MODES:
            for part in ("all", "a", "b"):

                def relevant(r, lv=lv, ruler=ruler, part=part):
                    return r["level"] == lv and r["grid"] == ruler and part in ("all", r["part"])

                sets = {}
                stats = {}
                for t in TESTS:
                    for who in ("full", "ref"):
                        rows = {v["seed"]: v for v in records[t, who] if relevant(v)}
                        n = len(rows)
                        require(n == (96 if part == "all" else 48), "missing arm")
                        sets[t, who] = rows
                        attr = {"level": lv, "grid": ruler, "part": part, "n": n}
                        sums = {name: sum(r[name] for r in rows.values()) for name in COSTS}
                        stats[t, who] = sums
                        totals.append({**attr, "side": who, "tag": t, **sums})
                    x, y = sets[t, "full"], sets[t, "ref"]
                    require(x.keys() == y.keys(), "changed controls")
                    row = {**attr, "tag": t}
                    for field in (
                        "delivered",
                        "enter",
                        "dead",
                        "liveOpen",
                        "stuck",
                        "help",
                        "rival",
                        "returnedSlot",
                        "returnedAllies",
                    ):
                        a, b = [stats[t, role][field] for role in ("full", "ref")]
                        row[field + "Full"] = a
                        row[field + "Ref"] = b
                        row[field + "Net"] = a - b
                    both = [i for i, v in x.items() if v["enter"] and y[i]["enter"]]
                    row["common"] = len(both)
                    row["commonFull"] = sum(x[i]["delivered"] for i in both)
                    row["commonRef"] = sum(y[i]["delivered"] for i in both)
                    row["low"] = row["deliveredNet"] - row["liveOpenRef"]
                    row["high"] = row["deliveredNet"] + row["liveOpenFull"]
                    row["gain"] = sum(x[i]["delivered"] > y[i]["delivered"] for i in x)
                    row["loss"] = sum(x[i]["delivered"] < y[i]["delivered"] for i in x)
                    require(row["gain"] - row["loss"] == row["deliveredNet"], "not paired")
                    pairs.append(row)
                for left, right in CHANGES:
                    effect = {**attr, "before": left, "after": right}
                    fixed = []
                    limits = []
                    for who in ("full", "ref"):
                        a = sets[left, who]
                        b = sets[right, who]
                        require(a.keys() == b.keys(), "different scenarios")
                        if (left, right) not in (
                            ("normal", "grip"),
                            ("normal", "quick"),
                            ("early", "late"),
                            ("second", "last"),
                            ("sign-early", "sign-late"),
                        ):
                            require(
                                all(a[i]["prefix"] == b[i]["prefix"] for i in a),
                                "approach depends on future contest",
                            )
                        up = sum(a[i]["delivered"] < b[i]["delivered"] for i in a)
                        down = sum(a[i]["delivered"] > b[i]["delivered"] for i in a)
                        effect[who + "Up"] = up
                        effect[who + "Down"] = down
                        effect[who] = delta = up - down
                        fixed.append((delta, delta))
                        limits.append(
                            (delta - stats[left, who]["liveOpen"], delta + stats[right, who]["liveOpen"])
                        )
                    effect.update(
                        net=effect["full"] - effect["ref"], label=classify(*fixed), withOpen=classify(*limits)
                    )
                    effects.append(effect)
    return totals, pairs, effects


def build(work, previous, output):
    require(
        all(not t.resolve().is_relative_to(ROOT.resolve()) for t in (work, previous, output)), "external only"
    )
    meta = initial.public()
    prior = earlier.public()
    packages = load(work, "programs")
    variants = load(work, "clock")
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for name, p in builder.ancestors(previous).items():
            folder = builder.build(Path(tmp), p)
            require(
                packages[name] == folder.name and clock.variant(Path(tmp), folder).name == variants[name],
                "rebuild",
            )
            for sub, refs in (("stage", packages), ("clock", variants)):
                verify_bundle(work / sub / refs[name], refs[name])
    raw = {}
    checks = {}
    records = {}
    for side, key, i in (("full", "react-start", 2), ("ref", "old-ref", 1)):
        old = load(previous, key)
        require(digest(old) == meta["parents"][i], "earlier checkpoint")
        for tag in TESTS:
            name = side + "-" + tag
            root = runs.TESTS[clock.SCENARIOS.get(tag, (tag,))[0]][0]
            rows = load(work, name)
            require([v["q"] for v in rows] == question(tag, side), "questions")
            raw[name] = digest(rows)
            groups = {m: {} for m in grid_policy.MODES}
            trace = records[tag, side] = []
            for n, x in enumerate(rows):
                q = x["q"]
                groups[q["grid"]][q["level"], q["seed"]] = x
                trace.append(audit.inspect(x, side, tag, root, old[n // 2]))
            checks[name] = grid_policy.choose(groups, audit.geometry)
            print(name, flush=True)
    primary = grid_policy.MODES[
        int(prior["primary"] == "alternating" or any(v["primary"] == "alternating" for v in checks.values()))
    ]
    totals, pairs, effects = contrast(records)
    history = initial.old.read(initial.PUBLIC / "history.csv")
    for name in ("label", "withOpen"):
        n = Counter(r[name] for r in effects if r["part"] == "all")
        history.append(dict(scope="1A-passage-" + name, n=sum(n.values()), **{k: n[k] for k in LABELS}))
    output.mkdir()
    files = [
        save(output, "steps", [v for m in records.values() for v in m], compress=True),
        save(output, "summary", totals),
        save(output, "paired", pairs),
        save(output, "changes", effects),
        save(output, "history", history),
    ]
    meta = {
        "primary": primary,
        "rankEligible": False,
        "basis": basis(),
        "starts": len(old),
        "samples": sum(map(len, records.values())),
        "programs": packages,
        "variants": variants,
        "geometry": checks,
        "hashes": raw,
        "files": files,
    }
    (output / "audit.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    public(output)


def public(folder=PUBLIC):
    meta = json.loads((folder / "audit.json").read_text())
    require(
        meta["basis"] == basis()
        and meta["starts"] == 192
        and not meta["rankEligible"]
        and meta["samples"] == len(TESTS) * 768
        and meta["hashes"].keys()
        == meta["geometry"].keys()
        == {s + "-" + t for s in ("full", "ref") for t in TESTS},
        "mismatched runs",
    )
    require(
        {r[0] for r in meta["files"]}
        == {"steps.csv.gz", "summary.csv", "paired.csv", "changes.csv", "history.csv"},
        "incomplete",
    )
    for name, n, code in meta["files"]:
        p = folder / name
        require(sha(p.read_bytes()) == code and len(initial.old.read(p)) == n, "damaged " + name)
    return meta


if __name__ == "__main__":
    build(*(Path(v) for v in sys.argv[1:]))
