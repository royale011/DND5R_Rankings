"""Rebuild a paired sensitivity study from committed receipts, including unknown outcomes."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_audit as audit
from . import grid_policy as policy
from . import grid_trials as trials
from . import harbor_archive as archive
from . import harbor_report as earlier
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .recovery_run import read
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/grid-20261214"
REF = trials.pairs.team.REF
FILES = (
    "grid_geometry.mjs",
    "grid_cove.mjs",
    "grid_stops.mjs",
    "grid_witness.mjs",
    "grid_policy.py",
    "grid_edition.py",
    "grid_trials.py",
    "grid_audit.py",
    "grid_report.py",
)


def group_key(q, place):
    world = q["world"]
    return (place, q["label"], world["subject"], world["partner"], world["seed"])


def check_manifest(info, mode):
    manifest = info["manifest"]
    require(digest(manifest) == info["edition"], "invalid day digest")
    require(
        all(
            manifest[k] == sha((HERE / k).read_bytes())
            for k in FILES
            if k.endswith(".mjs")
        ),
        "changed rule source",
    )
    require(
        manifest["grid_rule.mjs"]
        == sha(
            (
                "import {grid} from './grid_geometry.mjs';\nexport const rule=grid('"
                + mode
                + "');\n"
            ).encode()
        ),
        "bad mode binding",
    )


def inspect(index, series):
    require(
        index["rankEligible"] is False and index["sources"] == trials.edition.sources(),
        "unsupported sources",
    )
    registry = earlier.load(earlier.earlier.PUBLIC)
    choices = earlier.earlier.sources(registry["registry"], registry["coverage"])
    groups = index["groups"]
    require(
        len(groups) == len(series) and {g["edition"] for g in groups} == set(series),
        "duplicate or absent run",
    )
    batches = {m: {} for m in policy.MODES}
    readings = {}
    for spec, (parent, native, place, mode, plan) in zip(
        groups, trials.plans(), strict=True
    ):
        check_manifest(spec, mode)
        rows = series[spec["edition"]]
        require(
            (
                spec["parent"],
                spec["native"],
                spec["placement"],
                spec["mode"],
                spec["plan"],
                spec["records"],
            )
            == (parent, native, place, mode, digest(plan), digest(rows)),
            "wrong parent, condition, or record",
        )
        for q, row in zip(plan, rows, strict=True):
            key = group_key(q, place)
            require(key not in batches[mode], "duplicate opening")
            batches[mode][key] = (place, q, row)
            readings[mode, key] = audit.team(row, q, choices)
    selected = policy.choose(batches, audit.inspect)
    return batches, readings, selected


def classify(row):
    if row["vane"] is True:
        return "installed"
    if row["vane"] is False:
        return "incomplete"
    touch = row["grid"]["touch"]
    return "pending-" + (touch[0].split("-")[0] if touch else "survey")


def render(index, series):
    batches, readings, selected = inspect(index, series)
    live = selected["primary"]
    report = {
        "rules": selected,
        "rankEligible": False,
        "inputs": digest(index),
        "programs": {k: sha((HERE / k).read_bytes()) for k in FILES},
        "parents": digest(trials.edition.parents()),
        "openings": len(batches[live]),
        "plays": sum(len(group) for group in batches.values()),
    }
    comparisons = Counter()
    net = defaultdict(list)
    aggregate = defaultdict(Counter)
    actions = [
        [
            "placement",
            "condition",
            "actor",
            "partner",
            "seed",
            "rule",
            "outcome",
            "saved",
            "guideHide",
            "walkFt",
            "walkActions",
            "eyeFt",
            "eyeActions",
            "teleports",
            "ftPerCast",
            "trigger",
            "firstCell",
            "distanceFt",
            "channels",
            "leftWithBoth",
            "installedAt",
        ]
    ]
    for key in sorted(batches[live]):
        place, label, who, peer, seed = key
        observed = []
        for mode, group in batches.items():
            _, _q, row = group[key]
            raw = row["grid"]
            hide = next(
                (
                    die + 7
                    for _, act, die, ok in row["team"]["rolls"]
                    if act == "hide" and ok
                ),
                None,
            )
            hit = raw["touch"]
            mark = classify(row)
            host = "mixed" if peer == REF else "bard"
            item = row["port"]["items"]
            departed = all(x["departure"] is not None for x in item)
            final = max(row["installed"]) if None not in row["installed"] else None
            actions.append(
                [
                    *key,
                    mode,
                    mark,
                    row["saved"],
                    hide,
                    raw["walk"],
                    raw["moves"],
                    raw["flown"],
                    len(row["route"]["log"]),
                    len(raw["ranges"]),
                    next(iter(raw["ranges"]), None),
                    hit[1] if hit else None,
                    " ".join(map(str, hit[4])) if hit and hit[4] else None,
                    hit[2] if hit else None,
                    "+".join(hit[3]) if hit else None,
                    int(departed),
                    final,
                ]
            )
            aggregate[place, label, who, host, mode][mark] += 1
            observed.append(row)
            if who != REF and mode not in selected["quarantined"]:
                ref = place, label, REF, peer, seed
                net[place, label, who, host, mode].append(
                    ((row, readings[mode, key]), (group[ref][-1], readings[mode, ref]))
                )
        a, b = observed
        require(
            all(a[k] == b[k] for k in ("saved", "lost", "flow", "arrived")),
            "different rescue baseline",
        )
        require(
            a["team"]["ready"] == b["team"]["ready"]
            and a["team"]["support"] == b["team"]["support"],
            "different starting abilities",
        )
        # Compare only common attempts. Never require a party that was
        # interrupted to roll a check it no longer reaches.
        for u, v in zip(a["team"]["rolls"], b["team"]["rolls"]):
            require(u[1:] == v[1:], "unpaired Guide dice")
        comparisons[classify(a) + " -> " + classify(b)] += 1
    summary = [
        [
            "placement",
            "condition",
            "actor",
            "lineup",
            "rule",
            "days",
            "installed",
            "incomplete",
            "pending",
            "mainLow",
            "mainHigh",
            "pressureLow",
            "pressureHigh",
        ]
    ]
    for key, counts in sorted(aggregate.items()):
        n = counts.total()
        bounds = []
        if key in net:
            require(len(net[key]) == n, "missing substitute")
            pairs = earlier.audit.paired(net[key], "grid-day")
            bounds = [
                pairs[k]["bounds"][side]
                for k in ("main", "pressure")
                for side in ("low", "high")
            ]
        summary.append(
            [
                *key,
                n,
                counts["installed"],
                counts["incomplete"],
                n - counts["installed"] - counts["incomplete"],
                *(bounds or [None] * 4),
            ]
        )
    envelope = [
        [
            "placement",
            "rule",
            "entryToGem",
            "dragonToGem",
            "adjacentMin",
            "adjacentMax",
            "adjacentBeyond60Of26",
        ]
    ]
    for place in trials.matching.PLACES:
        for mode in policy.MODES:
            envelope.append([place, mode, *audit.envelope(place, mode)])
    report["outcomes"] = dict(comparisons)
    return {
        "summary.json": (
            json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode(),
        "conditions.csv": table(summary),
        "days.csv": table(actions),
        "approach.csv": table(envelope),
    }


def generate(work, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "fresh external output required",
    )
    data = (work / "grid.json").read_bytes()
    index = json.loads(data)
    series = {}
    for spec in index["groups"]:
        name = spec["edition"]
        require(digest(spec["manifest"]) == name, "malformed address")
        verify_bundle(work / name, name)
        verify_bundle(work / spec["native"], spec["native"])
        series[name] = read(work / (name + ".jsonl"))
    saved = {"inputs.json": data, **archive.store(series, {}), **render(index, series)}
    for k, b in saved.items():
        write(out / k, b)
    verify(out)


def verify(folder=PUBLIC):
    index = json.loads((folder / "inputs.json").read_bytes())
    series = archive.restore(folder, {})
    saved = {
        "inputs.json": encode(index),
        **archive.store(series, {}),
        **render(index, series),
    }
    require(
        set(saved) == {p.name for p in folder.iterdir()}
        and all((folder / k).read_bytes() == b for k, b in saved.items()),
        "changed grid study",
    )
    return json.loads(saved["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2, metavar=("RUN", "OUTPUT"))
    args = p.parse_args()
    if args.generate:
        generate(*args.generate)
    else:
        info = verify()
        print(info["plays"], info["rules"], info["outcomes"])
