"""Keep identical opening evidence, including the cases that never reach H8."""

import json
import sys
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import lane_results
from . import well_audit as audit
from . import well_follow as follow
from . import well_repeat as study
from . import well_runs as base
from .chain_catalog import require
from .chapter_trials import save
from .grid_policy import MODES, choose
from .live_pilot import sha
from .margin_review import LABELS, classify
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/well-20261221"
SIDES = study.SIDES
SETS = {"initial": (*base.ARMS, *follow.ARMS), "repeat": study.CONDITIONS}
PAIRS = (
    ("closed", "hands"),
    ("closed", "open"),
    ("hands", "exit"),
    ("closed", "exit"),
    ("open", "exit"),
    ("empty", "open"),
    ("open", "column"),
    ("column", "tight"),
    ("noFeather", "open"),
    ("withoutAid", "open"),
    ("sides", "exit"),
    ("exit", "bump"),
    ("bump", "fall"),
    ("reserve", "exit"),
    ("noAid", "exit"),
    ("rock", "cover"),
    ("exit", "cover"),
    ("watch", "open"),
    ("hold", "exit"),
    ("early", "late"),
    ("second", "last"),
    ("exit", "known"),
    ("known", "shown"),
)


def sources():
    files = [
        HERE / x
        for x in (
            "well_edition.py",
            "well_sources.json",
            "well_rules.mjs",
            "well_chamber.js.inc",
            "well_runs.py",
            "well_audit.py",
            "well_follow.py",
            "well_exit.js.inc",
            "well_repeat.py",
            "well_results.py",
            "lane_audit.py",
            "crag_trial.mjs",
            "outpost_gate.mjs",
            "grid_policy.py",
        )
    ]
    files.extend(lane_results.PUBLIC / n for n in ("audit.json", "cumulative.csv"))
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in files}


def verify_programs(previous, root, after):
    parents = base.parents(previous)
    originals = load(root, "links")
    children = load(after, "links")
    require(parents.keys() == originals.keys() == children.keys(), "incomplete roles")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        for k, p in parents.items():
            original = base.edition.build(Path(tmp), p)
            later = follow.build(Path(tmp), original)
            for home, version, program in [(root, originals[k], original), (after, children[k], later)]:
                require(version == program.name, "different branch")
                verify_bundle(home / "programs" / version, version)
    return {"before": originals, "after": children}


def prefix(x):
    # End before the first room action or newly observed obstacle.
    events = []
    for step in x["steps"]:
        v = step[4] or {}
        if v.get("action") == "inner-entry":
            break
        events.append(step)
    return digest([x["first"], x["reply"], x["asked"], x["guideBefore"], x["start"], x["began"], events])


def unchanged(x, y):
    return {k: v for k, v in x.items() if k != "q"} == {k: v for k, v in y.items() if k != "q"}


def panel(seed):
    if seed < study.STARTS[0]:
        return "a" if seed < 113000000 else "b"
    return "c" if seed < study.STARTS[1] else "d"


def initial(previous, root, after, book, stamps):
    for tag in base.ARMS:
        for side in SIDES:
            key = side + "-" + tag
            prior = side + "-" + base.ARMS[tag][0]
            inputs = load(previous, prior)
            require(digest(inputs) == book["hashes"][prior], "different signed approach")
            data = load(root, key)
            require([x["q"] for x in data] == base.questions(tag, side), "wrong questionnaire")
            stamps["initial/" + key] = digest(data)
            for x, y in zip(data, inputs, strict=True):
                require(prefix(x) == prefix(y), "arrival changed before new action")
                if tag == "closed":
                    require(unchanged(x, y), "sealed control drift")
            yield tag, side, data, len(data)
    for tag in follow.ARMS:
        first = follow.ARMS[tag][0]
        eligible = follow.select(root, first)
        for side in SIDES:
            key = side + "-" + tag
            cohort = load(after, key)
            stamps["initial/" + key] = digest(cohort)
            require(
                [r["q"] for r in cohort]
                == [q for q in follow.questions(tag, side) if study.address(q)[:2] in eligible],
                "wrong coverage",
            )
            by = {study.address(x["q"]): x for x in cohort}
            rows = []
            for x in load(root, side + "-" + first):
                k = study.address(x["q"])
                y = by.get(k, x)
                if k not in by:
                    require(not follow.pairs([x]), "skipped eligible clearance")
                else:
                    require(prefix(x) == prefix(y), "premature divergence")
                    # An enumeration or choice without real movement has
                    # no power to change the trial.
                    if not any(
                        (v or {}).get("action") == "lip-opening" and v["step"] for *_, v, _ in y["steps"]
                    ):
                        require(
                            x["reason"] == y["reason"] and x["remaining"] == y["remaining"],
                            "change without step",
                        )
                rows.append(y)
            yield tag, side, rows, len(cohort)


def repeat(folder, stamps):
    keys = study.cohort(folder)
    for side in SIDES:
        parent = load(folder, side + "-exit")
        for tag in study.CONDITIONS:
            name = side + "-" + tag
            cohort = load(folder, name)
            stamps["repeat/" + name] = digest(cohort)
            full = tag in ("closed", "exit")
            require(
                [v["q"] for v in cohort]
                == [q for q in study.cases(tag, side) if full or study.address(q)[:2] in keys],
                "wrong repeated coverage",
            )
            by = {study.address(x["q"]): x for x in cohort}
            rows = []
            for x in parent:
                k = study.address(x["q"])
                y = by.get(k, x)
                if k not in by:
                    require(not study.witnessed(x), "missing repeat")
                else:
                    require(prefix(x) == prefix(y), "changed opening")
                rows.append(y)
            yield tag, side, rows, len(cohort)


def rollup(rows, sets=SETS):
    tables = {}
    for x in rows:
        seed = x["seed"]
        reg = x["panel"]
        k = (reg, x["grid"], x["level"], x["arm"], x["side"])
        group = tables.setdefault(k, {})
        require(seed not in group, "duplicate opening")
        group[seed] = x
    totals = []
    paired = []
    effects = []
    for reg, arms in sets.items():
        pop = 48 if reg == "initial" else study.COUNT
        for grid, level, part in product(
            MODES, (1, 2), ("all", "a", "b") if reg == "initial" else ("all", "c", "d")
        ):
            n = pop * (2 if part == "all" else 1)
            attr = {"panel": reg, "grid": grid, "level": level, "part": part, "n": n}
            groups = {}
            values = {}
            for tag in arms:
                for side in SIDES:
                    seq = tables[reg, grid, level, tag, side]
                    group = {s: x for s, x in seq.items() if part in ("all", panel(s))}
                    require(len(group) == n, "incomplete group")
                    groups[tag, side] = group
                    total = {k: sum(int(x[k]) for x in group.values()) for k in audit.FIELDS}
                    require(total["missing"] + total["dead"] + total["safe"] == 4 * n, "lost survivor")
                    values[tag, side] = total
                    totals.append({**attr, "arm": tag, "side": side, **total})
                own, ref = [groups[tag, s] for s in SIDES]
                require(own.keys() == ref.keys(), "different pairs")
                margin = {**attr, "arm": tag}
                for k in (
                    "delivered",
                    "safe",
                    "dead",
                    "missing",
                    "open",
                    "seatSafe",
                    "otherSafe",
                    "contact",
                    "fallingDay",
                    "collateral",
                    "slots",
                ):
                    a, b = [values[tag, s][k] for s in SIDES]
                    margin[k + "Full"] = a
                    margin[k + "Ref"] = b
                    margin[k + "Net"] = a - b
                margin["gain"] = sum(int(x["delivered"]) > int(ref[k]["delivered"]) for k, x in own.items())
                margin["loss"] = sum(int(x["delivered"]) < int(ref[k]["delivered"]) for k, x in own.items())
                require(margin["gain"] - margin["loss"] == margin["deliveredNet"], "lost delivery")
                margin["low"] = margin["deliveredNet"] - margin["openRef"]
                margin["high"] = margin["deliveredNet"] + margin["openFull"]
                paired.append(margin)
            for first, last in PAIRS:
                if first not in arms or last not in arms:
                    continue
                row = {**attr, "before": first, "after": last}
                margins = []
                limits = []
                for side in SIDES:
                    x, y = groups[first, side], groups[last, side]
                    require(x.keys() == y.keys(), "different cases")
                    up = sum(int(x[k]["delivered"]) < int(y[k]["delivered"]) for k in x)
                    down = sum(int(x[k]["delivered"]) > int(y[k]["delivered"]) for k in x)
                    row[side + "Up"] = up
                    row[side + "Down"] = down
                    delta = row[side] = up - down
                    margins.append((delta, delta))
                    limits.append((delta - values[first, side]["open"], delta + values[last, side]["open"]))
                    for var in ("dead", "safe", "open", "falls", "aid"):
                        row[side + var] = values[last, side][var] - values[first, side][var]
                row.update(
                    net=row["full"] - row["ref"], direction=classify(*margins), withOpen=classify(*limits)
                )
                effects.append(row)
    return totals, paired, effects


def build(previous, root, after, fresh, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (previous, root, after, fresh, out)),
        "external evidence",
    )
    book = lane_results.public()
    links = verify_programs(previous, root, after)
    rows = []
    injuries = []
    geometry = {}
    counts = {}
    stamps = {}
    for reg, rec in [
        ("initial", initial(previous, root, after, book, stamps)),
        ("repeat", repeat(fresh, stamps)),
    ]:
        for tag, side, group, tests in rec:
            key = "/".join((reg, side + "-" + tag))
            counts[key] = tests
            grids = {m: {} for m in MODES}
            for x in group:
                q = x["q"]
                grids[q["grid"]][q["level"], q["seed"]] = x
                try:
                    r, land = audit.inspect(x, side, tag)
                except Exception as exc:
                    raise ValueError((key, study.address(q))) from exc
                rows.append({"panel": reg, **r})
                injuries.extend({"panel": reg, **t} for t in land)
            geometry[key] = choose(grids, audit.surface)
            print(key, len(group), tests, flush=True)
    require(geometry.keys() == counts.keys() == stamps.keys(), "missed receipt")
    totals, pairs, effects = rollup(rows)
    history = lane_results.initial.old.read(lane_results.PUBLIC / "cumulative.csv")
    for reg, field in product(SETS, ("direction", "withOpen")):
        c = Counter(t[field] for t in effects if t["panel"] == reg and t["part"] == "all")
        history.append(
            {"scope": "well-" + reg + "-" + field, "n": sum(c.values()), **{k: c[k] for k in LABELS}}
        )
    out.mkdir()
    files = [
        save(out, "steps", rows, compress=True),
        save(out, "landings", injuries),
        save(out, "teams", totals),
        save(out, "margins", pairs),
        save(out, "changes", effects),
        save(out, "history", history),
    ]
    report = {
        "rankEligible": False,
        "links": links,
        "sources": sources(),
        "hashes": stamps,
        "measures": geometry,
        "executed": counts,
        "rows": len(rows),
        "trials": sum(counts.values()),
        "primary": "alternating"
        if book["primary"] == "alternating" or any(t["primary"] == "alternating" for t in geometry.values())
        else "square",
        "files": files,
    }
    (out / "audit.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    public(out)


def public(folder=PUBLIC):
    info = json.loads((folder / "audit.json").read_bytes())
    names = {
        "/".join((panel, side + "-" + tag)) for panel, tags in SETS.items() for side in SIDES for tag in tags
    }
    require(
        not info["rankEligible"]
        and info["sources"] == sources()
        and info["hashes"].keys() == info["measures"].keys() == info["executed"].keys() == names
        and info["trials"] == sum(info["executed"].values())
        and info["rows"] == 768 * len(SETS["initial"]) + 16 * study.COUNT * len(SETS["repeat"]),
        "stale cohort",
    )
    require(
        {v[0] for v in info["files"]}
        == {"steps.csv.gz", "landings.csv", "teams.csv", "margins.csv", "changes.csv", "history.csv"},
        "missing result",
    )
    for k, n, h in info["files"]:
        p = folder / k
        require(h == sha(p.read_bytes()) and len(lane_results.initial.old.read(p)) == n, "different " + k)
    return info


if __name__ == "__main__":
    build(*(Path(s) for s in sys.argv[1:]))
