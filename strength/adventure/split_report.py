"""Rebuild both complete grids, including the substitute and the non-split openings."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import contest_report as previous
from . import contest_scores as scoring
from . import grid_policy
from . import split_audit as audit
from . import split_boundary as boundary
from . import split_edition as edition
from . import split_trials as trials
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .recovery_run import read
from .validation import digest, encode, verify_bundle

PUBLIC = previous.PUBLIC.parent / "split-20261214"
FILES = (
    *edition.FILES,
    "split_audit.py",
    "split_boundary.py",
    "split_edition.py",
    "split_report.py",
    "split_trials.py",
)
LABELS = ["rule", "cohort", "watch", "policy", "waitSeconds"]
SCORES = [
    k + t
    for k in ("day", "pirates", "dayNet", "piratesNet")
    for t in ("", "Low", "High")
]


def inspect(mode, key, data):
    if key[0] == "screen":
        boundary.screen(data, mode)
    else:
        audit.inspect(mode, key, data)


def admit(index, series):
    manifest = json.loads((previous.PUBLIC / "inputs.json").read_bytes())
    base = previous.restore(previous.PUBLIC)
    require(index["rankEligible"] is False, "diagnostic only")
    found = set()
    batches = {k: {} for k in grid_policy.MODES}
    parents = {}
    for spec, (mode, control, wait, jobs) in zip(
        index["groups"], trials.batches(), strict=True
    ):
        name = spec["edition"]
        rows = series[name]
        packet, native = boundary.packets(manifest, mode, control, wait)
        files = spec["files"]
        require(
            name not in found
            and digest(files) == name
            and spec["parent"] == packet["edition"]
            and native == spec["native"]
            and spec["choices"] == digest(jobs)
            and spec["records"] == digest(rows)
            and (spec["mode"], spec["control"], spec["wait"]) == (mode, control, wait),
            "different parent, input or records",
        )
        found.add(name)
        require(
            set(files) == set(packet["manifest"]) | set(edition.FILES)
            and all(files[k] == sha((HERE / k).read_bytes()) for k in edition.FILES),
            "changed decision program",
        )
        patched = {
            "storm_cove_policy.mjs",
            "storm.mjs",
            "contest_day.mjs",
            "harbor_check.mjs",
            "contest_observer.mjs",
        }
        require(
            all(
                files[k] == value
                for k, value in packet["manifest"].items()
                if k not in patched
            ),
            "changed an independent rule",
        )
        parent = parents[mode, control, wait] = boundary.tracks(
            manifest, base, mode, control, wait
        )
        if wait and not control:
            for k, v in parent.items():
                batches[mode]["screen", *k] = v
        for q, r in zip(jobs, rows, strict=True):
            w = q["world"]
            cfg = w["situation"]
            key = (q["label"], wait, cfg["rescue"], cfg["delay"], w["seed"], control)
            require(
                key not in batches[mode]
                and r["rankEligible"] is False
                and (r["mode"], r["label"], r["seed"]) == (mode, q["label"], w["seed"]),
                "opening mismatch",
            )
            if key[0] == "replication":
                boundary.same_history(
                    r, parent["recover", r["seed"]], courier=key[2] == "courier"
                )
            paired = batches[mode].get((key[0], wait, "courier", 6, r["seed"], control))
            if paired:
                boundary.same_history(r, paired[0])
            if control:
                original = batches[mode][(*key[:-1], False)][0]
                require(
                    [x[1:] for x in r["checks"]] == [x[1:] for x in original["checks"]],
                    "substitute Guide rolls changed",
                )
            batches[mode][key] = (r, audit.validate(r, q))
    require(set(series) == found, "orphan record")
    return batches, parents, grid_policy.choose(batches, inspect)


def option(row, proof, origin):
    ledger = row["relief"]["ledger"]
    m = row["relief"]["mission"]
    first = row["rally"]["first"]
    trips = row["rally"]["trips"]
    before = boundary.external(origin)
    out = boundary.external(row)
    dead = sum(x[3] for x in row["slots"])
    rate = Counter(v["key"] for v in ledger)
    return {
        "first": first["at"] if first else None,
        "caster": first["caster"] if first else "",
        "cargo": len(first["objects"]) if first else None,
        "slots": first["remaining"] if first else None,
        "choice": ledger[0]["intent"] if ledger else "",
        "state": m["state"] if m else "",
        "leftAt": max((x["departure"] for x in trips), default=None),
        "mountedAt": (
            max(x["mounted"] for x in row["port"]["items"]) if row["vane"] else None
        ),
        "jumps": len(proof["jumps"]),
        "heals": rate["heal"],
        "checks": rate["medicine"],
        "stabilized": sum(v["key"] == "medicine" and v["stable"] for v in ledger),
        "passengers": sum(len(j["ids"]) == 2 for j in proof["jumps"]),
        "outside": len(out),
        "outsideDelta": len(out) - len(before),
        "lostOutside": " ".join(sorted(before - out)),
        "extraOutside": " ".join(sorted(out - before)),
        "dead": dead,
        "deathDelta": dead - sum(x[3] for x in origin["slots"]),
        "ended": (row["battle"]["ending"] or {}).get("reason", ""),
    }


def aggregate(values):
    ks = Counter()
    for r, details, _, origin in values:
        ks["runs"] += 1
        ks["restored"] += r["vane"] is True
        ks["unresolved"] += r["vane"] is None
        ks["added"] += r["vane"] is True and origin["vane"] is not True
        ks["lost"] += r["vane"] is not True and origin["vane"] is True
        ks["inward"] += details["jumps"] > 0
        ks["back"] += details["state"] == "back"
        for name in ("dead", "heals", "checks", "stabilized", "passengers"):
            ks[name] += details[name]
        ks["fewerOutside"] += details["outsideDelta"] < 0
        ks["moreOutside"] += details["outsideDelta"] > 0
        ks["higherDeaths"] += details["deathDelta"] > 0
        ks["lowerDeaths"] += details["deathDelta"] < 0
    stats = [
        v
        for t in zip(*(x[2] for x in values), strict=True)
        for v in scoring.average(list(t))
    ]
    return ks, stats


def render(index, series):
    batches, parents, decision = admit(index, series)
    cases = []
    screens = [boundary.SCREEN_COLUMNS]
    stats = []
    for mode, records in batches.items():
        if mode in decision["quarantined"]:
            continue
        groups = defaultdict(list)
        for key, (r, proof) in sorted(
            (k, v) for k, v in records.items() if k[0] != "screen" and not k[-1]
        ):
            label, wait, plan, delay, seed, _ = key
            peer = records[(*key[:-1], True)][0]
            origin = records[label, wait, "courier", 6, seed, False][0]
            if label == "fresh":
                ref = records[label, wait, "stay", 6, seed, False][0]
                boundary.same_history(origin, ref, courier=True)
            else:
                ref = parents[mode, False, False]["recover", seed]
            divided = boundary.split(ref)
            info = option(r, proof, origin)
            scores = audit.measure(r)
            delta = scoring.compare(scores, audit.measure(peer))
            points = (scores["day"], scores["pirates"], delta["day"], delta["pirates"])
            if not cases:
                cases.append(
                    [
                        *LABELS,
                        "seed",
                        "splitBefore",
                        "before",
                        "courier",
                        "restored",
                        "substitute",
                        *info,
                        *SCORES,
                    ]
                )
            cases.append(
                [
                    mode,
                    label,
                    wait,
                    plan,
                    delay,
                    seed,
                    divided,
                    ref["vane"],
                    origin["vane"],
                    r["vane"],
                    peer["vane"],
                    *info.values(),
                    *[s[k] for s in points for k in ("score", "low", "high")],
                ]
            )
            groups[label, wait, plan, delay, "all"].append((r, info, points, origin))
            if divided:
                groups[label, wait, plan, delay, "split"].append(
                    (r, info, points, origin)
                )
            # Restrict the comparison to the same visible opportunity. Do
            # not choose whichever route won, or use the split as a trigger.
            if boundary.conditional(origin["rally"]["first"]):
                groups[label, wait, plan, delay, "oneGemReserve"].append(
                    (r, info, points, origin)
                )
        for key, values in sorted(groups.items()):
            counts, points = aggregate(values)
            if not stats:
                stats.append([*LABELS, "subset", *counts, *SCORES])
            stats.append([mode, *key, *counts.values(), *points])
        for k, r in sorted(parents[mode, False, True].items()):
            result = boundary.screen(r, mode)
            if result:
                screens.append(result)
    summary = {
        "rankEligible": False,
        "inputs": digest(index),
        "prior": sha((previous.PUBLIC / "summary.json").read_bytes()),
        "programs": {k: sha((HERE / k).read_bytes()) for k in FILES},
        "rules": decision,
        "runs": sum(map(len, series.values())),
        "paired": len(cases) - 1,
        "conditional": len(screens) - 1,
    }
    return {
        **previous.collect(series),
        "inputs.json": encode(index),
        "summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
        "cases.csv": table(cases),
        "cohorts.csv": table(stats),
        "stable.csv": table(screens),
    }


def verify(folder=PUBLIC):
    result = render(
        json.loads((folder / "inputs.json").read_bytes()), previous.restore(folder)
    )
    require(
        {f.name for f in folder.iterdir()} == set(result)
        and all((folder / k).read_bytes() == data for k, data in result.items()),
        "modified results",
    )
    return json.loads(result["summary.json"])


def generate(work, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "fresh external output required",
    )
    index = json.loads((work / "split.json").read_bytes())
    series = {}
    for spec in index["groups"]:
        name = spec["edition"]
        require(name == digest(spec["files"]), "invalid package address")
        verify_bundle(work / name, name)
        series[name] = read(work / (name + ".jsonl"))
    for k, v in render(index, series).items():
        write(out / k, v)
    return verify(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2, metavar=("WORK", "OUT"))
    args = p.parse_args()
    report = generate(*args.generate) if args.generate else verify()
    print(report["runs"], report["paired"], report["conditional"], report["rules"])
