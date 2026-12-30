"""Level 13 paired evidence, with exact trios and role-safe survival counts."""

import json
import sys
from collections import Counter, defaultdict
from itertools import pairwise, product
from pathlib import Path

from strength.storage import ROOT

from . import lane_results as data
from . import lane_trios as trials
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import classify
from .validation import digest

HERE = Path(__file__).parent
FIELDS = (*trials.METRICS, *trials.OBSERVED)

PARTS = ("all", "a", "b")


def basis():
    return {
        file: sha((HERE / file).read_bytes())
        for file in (
            "lane_position.py",
            "lane_area.py",
            "lane_trios.py",
            "lane_trio_report.py",
            "choice_battle.py",
            "choice_climb.py",
            "choice_continue.py",
            "choice_giant.py",
            "choice_passage.py",
            "choice_people.py",
            "choice_station.py",
            "fort_field.py",
            "fort_hostiles.py",
            "fort_map.py",
            "fort_orders.py",
            "fort_encounter.py",
            "watch_trail.py",
            "timely_trials.py",
            "secure_cases.py",
            "secure_people.py",
            "cordon_grants.py",
            "lane_sources.json",
        )
    }


def validate(r):
    require(all(type(r[k]) is int and r[k] >= 0 for k in FIELDS), "invalid count")
    require(r["safe"] + r["dead"] + r["open"] == 4, "survival ledger")
    if r["day"] == "station":
        require(
            r["task"] <= r["clear"] <= r["arrived"] <= 1
            and r["patrol"] <= 3
            and not (r["home"] and r["task"])
            and not (r["den"] or r["mouth"] or r["acquired"]),
            "station contract",
        )
    else:
        require(
            r["task"] == int(r["safe"] > 0) <= r["acquired"] <= r["mouth"] <= r["den"] <= 1
            and not (r["patrol"] or r["arrived"] or r["home"] or r["clear"]),
            "physical delivery",
        )
    require(
        r["lessRisk"] <= r["reroutes"]
        and r["space"] <= r["reroutes"]
        and r["partialFeet"] <= r["feet"]
        and r["cutShort"] <= r["walks"]
        and (r["arm"] in ("space", "gaze", "snare", "area") or not r["reroutes"]),
        "movement ledger",
    )
    if r["arm"] in ("old", "debit", "assist"):
        require(not any(r[k] for k in trials.OBSERVED if k.endswith("Ties")), "unscheduled tie")


def rows(raw):
    cases = trials.choice_people.cases("fresh")
    require([j[0] for j in raw] == [c[0] for c in cases] and len(raw) == 572, "different panel")
    halves = [{tuple(x[2]) for x in batch} for batch in (cases[:286], cases[286:])]
    require(halves[0] == halves[1] and len(halves[0]) == 286, "biased trios")
    for n, ((seed, z), (_, seats, trio)) in enumerate(zip(raw, cases, strict=True)):
        for (role, day, mode, arm, metrics, observations), key in zip(
            z,
            (
                (r, d, m, k)
                for r, d, m in product(trials.ROLES, trials.DAYS, trials.MODES)
                for k in trials.plans(d)
            ),
            strict=True,
        ):
            require((role, day, mode, arm) == key, "missing control")
            r = {
                "seed": seed,
                "part": "ab"[n // 286],
                "seat": seats.index(0),
                "trio": "/".join(trio),
                "role": role,
                "day": day,
                "grid": mode,
                "arm": arm,
                **dict(zip(FIELDS, metrics + observations, strict=True)),
            }
            validate(r)
            yield r


def summary(records):
    buckets = defaultdict(dict)
    for r in records:
        for part in ("all", r["part"]):
            group = buckets[r["day"], r["grid"], part, r["role"], r["arm"]]
            require(r["seed"] not in group, "repeated case")
            group[r["seed"]] = r
    total = []
    margins = []
    movement = []
    for day, grid, part in product(trials.DAYS, trials.MODES, PARTS):
        n = 572 if part == "all" else 286
        attr = {"day": day, "grid": grid, "part": part, "n": n}
        data = {}
        for role, arm in product(trials.ROLES, trials.plans(day)):
            trials_by_seed = buckets[day, grid, part, role, arm]
            require(len(trials_by_seed) == n, "short series")
            data[role, arm] = trials_by_seed
            v = Counter()
            for row in trials_by_seed.values():
                v.update({k: row[k] for k in FIELDS})
            total.append(
                {
                    **attr,
                    "role": role,
                    "arm": arm,
                    **v,
                    "changedPosition": sum(int(r["reroutes"] > 0) for r in trials_by_seed.values()),
                    "shared": sum(int(r["sharedStop"] > 0) for r in trials_by_seed.values()),
                }
            )
        for arm in trials.plans(day):
            a, b = (data[role, arm] for role in trials.ROLES)
            require(a.keys() == b.keys(), "unmatched pair")
            r = {**attr, "arm": arm}
            for k in trials.METRICS:
                r[k + "Net"] = sum(x[k] - b[i][k] for i, x in a.items())
            r["gain"] = sum(x["task"] > b[i]["task"] for i, x in a.items())
            r["loss"] = sum(x["task"] < b[i]["task"] for i, x in a.items())
            require(r["gain"] - r["loss"] == r["taskNet"], "unmatched outcome")
            margins.append(r)
        pairs = list(pairwise(k for k in trials.plans(day) if k not in ("gaze", "snare")))
        if day == "colossus":
            pairs.extend([("space", "gaze"), ("space", "snare"), ("gaze", "area"), ("snare", "area")])
        for first, last in pairs:
            changes = {**attr, "before": first, "after": last}
            for role in trials.ROLES:
                start, end = data[role, first], data[role, last]
                require(start.keys() == end.keys(), "missing baseline")
                for label, sign in (("up", 1), ("down", -1)):
                    changes[role + label] = sum(end[k]["task"] - x["task"] == sign for k, x in start.items())
                changes[role] = changes[role + "up"] - changes[role + "down"]
                for seed, x in start.items():
                    y = end[seed]
                    relevant = {
                        "debit": ("cutShort", "sharedStop", "stood", "fallen"),
                        "assist": ("packFirst",),
                        "neutral": trials.OBSERVED[:4],
                        "space": ("reroutes",),
                        "gaze": ("gazeTies",),
                        "snare": ("trapTies",),
                        "area": (
                            ("trapTies",)
                            if first == "gaze"
                            else ("gazeTies",)
                            if first == "snare"
                            else ("gazeTies", "trapTies")
                        ),
                    }[last]
                    if any(x[k] != y[k] for k in trials.METRICS):
                        require(any(y[k] for k in relevant), "effect without intervention")
            a, b = [changes[k] for k in trials.ROLES]
            changes.update(net=a - b, label=classify((a, a), (b, b)))
            movement.append(changes)
    return total, margins, movement


def build(source, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (source, out)), "use external folders"
    )
    raw = json.loads((source / "sums.json").read_bytes())
    details = list(rows(raw))
    totals, net, deltas = summary(details)
    out.mkdir()
    info = {
        "basis": basis(),
        "rankEligible": False,
        "jobs": digest(raw),
        "openings": len(raw),
        "files": [
            save(out, "trios", details, compress=True),
            save(out, "teams", totals),
            save(out, "margins", net),
            save(out, "interventions", deltas),
        ],
    }
    (out / "third.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=data.PUBLIC):
    report = json.loads((folder / "third.json").read_bytes())
    require(
        report["basis"] == basis() and not report["rankEligible"] and report["openings"] == 572,
        "changed sources",
    )
    require(
        {k: n for k, n, _ in report["files"]}
        == {"trios.csv.gz": 27456, "teams.csv": 144, "margins.csv": 72, "interventions.csv": 72},
        "incomplete trios",
    )
    for file, n, h in report["files"]:
        p = folder / file
        require(sha(p.read_bytes()) == h and len(data.initial.old.read(p)) == n, "damaged " + file)
    return report


if __name__ == "__main__":
    build(*(Path(p) for p in sys.argv[1:]))
