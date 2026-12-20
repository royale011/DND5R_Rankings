"""Publish field observations with separate clocks and without changing ranks."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import afterguard_care as support
from . import afterguard_cases as cases
from . import afterguard_distinct as independent
from . import afterguard_results as result
from . import afterguard_stage as staging
from . import recontact_early
from . import recontact_report as workshop
from . import sortie_report as parent
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "afterguard_sources.json"
PUBLIC = parent.PUBLIC.parent / "afterguard-20261220"
SIMPLE = {"history", "following", "workshop", "confirmations", "schedules", "outcomes", "openings"}


def code():
    return {
        p.name: sha(p.read_bytes())
        for name in ("afterguard_", "recontact_")
        for p in sorted(HERE.glob(name + "*.py"))
    }


def verify():
    parent.verify()
    parent.public()
    pins = json.loads(PINS.read_bytes())
    for file, q, h in pins["sources"]:
        require(digest(read(file, q)) == h, "changed source " + file + q)
    for file, h in pins["files"].items():
        require(sha((ROOT / file).read_bytes()) == h, "changed input " + file)
    return pins


def public(folder=PUBLIC):
    note = json.loads((folder / "audit.json").read_bytes())
    require(
        note["rankEligible"] is False and note["code"] == code() and note["pins"] == sha(PINS.read_bytes()),
        "changed watch",
    )
    names = set()
    for file, n, h in note["files"]:
        require(
            n and file not in names and sha((folder / file).read_bytes()) == h, "missing or changed " + file
        )
        names.add(file)
    require(
        {
            "events.csv.gz",
            "following.csv",
            "workshop.csv",
            "contact.csv.gz",
            "changes.csv.gz",
            "history.csv",
            "roster.csv.gz",
            "batches.csv.gz",
            "confirmations.csv",
            "schedules.csv",
            "rest.csv.gz",
            "care.csv.gz",
            "stage.csv.gz",
            "paired.csv.gz",
            "entry.csv.gz",
            "outcomes.csv",
            "openings.csv",
        }
        <= names,
        "partial sample",
    )
    return note


def comparisons(t):
    obs = {
        (r["sample"], r["mode"], r["who"], r["plan"], r["cut"]): r
        for r in t["workshop"]
        if r["hand"] == "current"
    }
    for (sample, m, who, plan, p), before in sorted(obs.items()):
        if who != "Cleric" or p != "old":
            continue
        for cut in ("turn", "door"):
            a = obs[sample, m, who, plan, cut]
            b = obs[sample, m, "Ref", plan, cut]
            ref = obs[sample, m, "Ref", plan, "old"]
            for field in ("pillar", "exit", "defeat"):
                plus = a[field] - before[field]
                other = b[field] - ref[field]
                t["confirmations"].append(
                    {
                        "sample": sample,
                        "mode": m,
                        "plan": plan,
                        "cut": cut,
                        "metric": field,
                        "actorBefore": before[field],
                        "refBefore": ref[field],
                        "actorNow": a[field],
                        "refNow": b[field],
                        "extra": plus,
                        "netChange": plus - other,
                        "opposite": int(plus * (plus - other) < 0),
                    }
                )


def short_windows(tables):
    # An upper bound on free time. No one receives Hit Dice, slots or features for waiting.
    for r in tables["events"]:
        if r["plan"] != "actual" or not r["met"] or not r["waited"]:
            continue
        wakes = {i: t for i, _, _, t, _ in json.loads(r["timeline"]) if i < 4}
        alive = {i for i in range(4) if not r["deaths"] >> i & 1}
        require(wakes.keys() <= alive and len(alive) - len(wakes) == r["awake"], "unknown helper")
        ticks = [max(0, r["action"] - wakes.get(i, r["ready"])) if i in alive else 0 for i in range(4)]
        opportunity = sum(1 << i for i, n in enumerate(ticks) if n >= 600)
        tables["rest"].append(
            {k: r[k] for k in ("seed", "identity", "role", "variant", "mode", "waited")}
            | {
                "hour": int(r["waited"] >= 600),
                "possible": opportunity,
                "persons": opportunity.bit_count(),
                "availableRounds": "/".join(map(str, ticks)),
            }
        )


def timing_pairs(tables):
    grouped = defaultdict(dict)
    for row in tables["entry"]:
        grouped[row["mode"], row["sample"], row["seed"], row["who"]][row["gate"]] = row
    for (m, b, s, w), stages in sorted(grouped.items()):
        require(set(stages) == {"now", "one", "two"}, "missing paired strategy")
        for window in ("old", "turn", "door"):
            a, z, c = (stages[gate][window] for gate in ("now", "one", "two"))
            tables["paired"].append(
                {
                    "mode": m,
                    "sample": b,
                    "seed": s,
                    "who": w,
                    "cut": window,
                    "now": a,
                    "one": z,
                    "two": c,
                    "allKnown": int("?" not in a + z + c),
                    "endpointsKnown": int("?" not in a + c),
                    "samePoints": int(a == "Y--" and c == "-Y-"),
                }
            )


def final_checks(tables):
    short_windows(tables)
    timing_pairs(tables)
    # The repeated opportunities share the opening. Count a seed once in
    # coverage, and never silently remove an influential one from grading.
    for mode in ("square", "alternating"):
        people = [
            r
            for r in tables["roster"]
            if r["mode"] == mode and r["plan"] == "actual" and r["identity"] != "Ref"
        ]
        attempts = [
            r
            for r in tables["events"]
            if r["mode"] == mode and r["plan"] == "actual" and r["met"] and r["identity"] != "Ref"
        ]
        by_seed = Counter(r["seed"] for r in attempts)
        totals = Counter((r["identity"], r["variant"]) for r in attempts)
        for r in people:
            require(totals[r["identity"], r["variant"]] == r["joined"], "missing handoff")
        for seed, n in by_seed.most_common():
            group = [r for r in attempts if r["seed"] == seed]
            tables["openings"].append(
                {
                    "mode": mode,
                    "seed": seed,
                    "joined": n,
                    "only": sum(totals[r["identity"], r["variant"]] == 1 for r in group),
                    "wait": sum(bool(r["waited"]) for r in group),
                    "replaced": sum(r["method"] != "own" for r in group),
                }
            )
        departures = Counter()
        for r in tables["changes"]:
            if r["mode"] != mode or r["identity"] == "Ref":
                continue
            for i in range(4):
                labels = tuple(
                    "safe" if r[k + "Safe"] >> i & 1 else "dead" if r[k + "Dead"] >> i & 1 else "open"
                    for k in ("prior", "now")
                )
                if labels[0] != labels[1]:
                    departures[labels] += 1
        for (a, b), n in sorted(departures.items()):
            tables["outcomes"].append({"mode": mode, "before": a, "after": b, "count": n})
    # Cross-day observations are outside both sets of totals.
    old = {
        (int(r["seed"]), r["identity"], r["variant"], r["mode"]): r
        for r in parent.results.rows(parent.PUBLIC / "contact/contact.csv")
    }
    for r in tables["following"]:
        receipt = old.pop((r["seed"], r["identity"], r["variant"], r["mode"]))
        require(
            all(str(v) == receipt[k] for k, v in r.items() if k != "role"), "changed revisit requires review"
        )
    require(not old, "lost revisit")
    for (mode, gate, who, batch), values in sorted(panels(tables["entry"]).items()):
        require(len(values) == 64, "incomplete timing control")
        for cut in ("old", "turn", "door"):
            masks = Counter(r[cut] for r in values)
            tables["schedules"].append(
                {
                    "mode": mode,
                    "gate": gate,
                    "who": who,
                    "sample": batch,
                    "cut": cut,
                    "n": len(values),
                    "loss": sum(r["loss"] for r in values),
                    "pillar": sum(v for k, v in masks.items() if k[0] == "Y"),
                    "exit": sum(v for k, v in masks.items() if k[1] == "Y"),
                    "defeat": sum(v for k, v in masks.items() if k[2] == "Y"),
                    "different": sum(v for k, v in masks.items() if k[0] != k[2] and "?" not in (k[0], k[2])),
                    "open": sum(v for k, v in masks.items() if "?" in k),
                    "low": sum(workshop.bounds(k)[0] * v for k, v in masks.items()),
                    "high": sum(workshop.bounds(k)[1] * v for k, v in masks.items()),
                }
            )
    require(len(tables["schedules"]) == 72, "unpaired timing")


def panels(rows):
    data = defaultdict(list)
    for r in rows:
        data[r["mode"], r["gate"], r["who"], r["sample"]].append(r)
    return data


def build(files, prior, later, merged, scene, dest):
    require(
        not dest.exists()
        and all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (prior, later, merged, scene, dest)),
        "new external folder",
    )
    pins = verify()
    start = code()
    grid = parent.geometry()
    jobs, *_ = cases.trial.load(files[:-1], files[-1], "whole")
    tables = defaultdict(list)
    main = result.record(tables, prior, later, merged, [k for k, _ in jobs])
    print("station", main, flush=True)
    bench = workshop.report(scene, tables)
    comparisons(tables)
    extra = {
        g: recontact_early.audit(scene.parent / location, scene, tables, g)
        for g, location in (("now", "early"), ("one", "oneRound"))
    }
    check = independent.compare(merged, merged.parent / "distinct")
    require(
        check[0] == 34650
        and check[1] == pins["distinct"]
        and {k: v["raw"] for k, v in extra.items()} == pins["entry"],
        "identity or timing probe changed",
    )
    final_checks(tables)
    main["care"] = support.report(merged.parent / "bounded" / "care", tables)
    main["stage"] = staging.report(merged.parent / "bounded", tables)
    require(main["care"] == pins["care"] and main["stage"] == pins["stage"], "changed treatment controls")
    require(
        main["data"] == pins["raw"] and bench["raw"] == pins["workshop"] and code() == start, "mixed runs"
    )
    dest.mkdir()
    output = []
    for name, rows in sorted(tables.items()):
        if name == "opposite" and not rows:
            continue
        require(rows and all(tuple(row) == tuple(rows[0]) for row in rows), "different columns " + name)
        output.append(save(dest, name, rows, compress=name not in SIMPLE))
    audit = {
        "rankEligible": False,
        "code": start,
        "pins": sha(PINS.read_bytes()),
        "grid": grid,
        "files": output,
        "station": main,
        "verifiedHands": check,
        "entry": extra,
        "workshop": bench,
    }
    (dest / "audit.json").write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n")
    public(dest)
    print("receipts", len(output), sum(v[1] for v in output), flush=True)


if __name__ == "__main__":
    *files, prior, later, merged, scene, dest = map(Path, sys.argv[1:])
    build(files, prior, later, merged, scene, dest)
