"""A single, same-destination acknowledgement. Compare priority without giving a free new action."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import backup_consent_report as previous
from . import contest_report as archive
from . import draw_cove_report as dice
from . import grid_policy as grid
from . import shore_check as audit
from . import shore_odds as odds
from . import shore_trials as trials
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = previous.PUBLIC.parent / "shore-20261215"
CHANGES = {
    "contest_day.mjs",
    "split_return.mjs",
    "contest_rounds.mjs",
    "split_rally.mjs",
    "shore_aid.mjs",
    "storm_cove_policy.mjs",
    "contest_observer.mjs",
    "harbor_check.mjs",
}


def read(path):
    stamp, groups = json.loads((path / "complete.json").read_bytes())
    plan = json.loads((path / "plan.json").read_bytes())
    require(plan == trials.plan() and digest(plan) == stamp, "changed agreement")
    versions = []
    data = {}
    for (mode, _, native, jobs), (m, uid, pins) in zip(
        trials.groups(), groups, strict=True
    ):
        require(mode == m, "unmatched grid")
        for n in (native, uid):
            verify_bundle(path / n, n)
        rows = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            k, s, values = json.loads((path / f"{uid}-{i}.json").read_bytes())
            require(
                k == digest(jobs[i : i + 64])
                and pin == s == digest(values)
                and len(values) == 64,
                "changed replay",
            )
            rows.extend(values)
        versions.append(
            [uid, json.loads((path / uid / "manifest.json").read_bytes()), digest(rows)]
        )
        data[mode] = rows
    return {"plan": plan, "versions": versions}, data


def match(index, data):
    require(
        index["plan"] == trials.plan() and set(data) == set(grid.MODES),
        "unrecognized scope",
    )
    parent = json.loads((previous.PUBLIC / "inputs.json").read_bytes())["secondary"][
        "runs"
    ]
    old = archive.restore(previous.PUBLIC)
    batches = {m: {} for m in grid.MODES}
    for (mode, base, native, jobs), (_, prior, _), (uid, files, stamp) in zip(
        trials.groups(), parent, index["versions"], strict=True
    ):
        require(
            set(files) == set(prior) | {"shore_aid.mjs"}
            and {k for k in files if files[k] != prior.get(k)} == CHANGES
            and files["shore_aid.mjs"] == sha((HERE / "shore_aid.mjs").read_bytes())
            and digest(files) == uid
            and digest(data[mode]) == stamp,
            "changed scene or participants",
        )
        controls = {(r["label"], r["seed"]): r for r in old[mode + "-both"]}
        require(len(controls) == 320, "incomplete historical cohort")
        for q, r in zip(jobs, data[mode], strict=True):
            key = q["label"], q["world"]["seed"], q["world"]["situation"]["priority"]
            require(key not in batches[mode], "duplicate scene")
            batches[mode][key] = q, r, controls[key[:2]]
    return batches


def outcome(row):
    members = row["stopEvidence"]["people"]
    require(
        len(members) == 4
        and {x[0] for x in members} == set(audit.original.coast.NAMES)
        and all(
            p[:3] == [x[0], x[2], x[3]] and p[6] == x[6]
            for p, x in zip(members, row["slots"], strict=True)
        )
        and all(not d or (not h and not stable) for _, h, d, stable, *_ in members),
        "invalid final outcomes",
    )
    safe = {
        v[0]
        for v in members
        if not v[2] and (v[1] or v[3]) and v[6] in audit.original.coast.shore.SHELTER
    }
    dead = {v[0] for v in members if v[2]}
    return safe, dead


def details(r, old, alternative):
    x = r["shore"]
    t = x["trip"]
    a, z = outcome(r)
    b, d = outcome(old)
    death = t is not None and t["final"][1]
    mission = r["relief"]["mission"] or {}
    handoffs = sum(u["kind"] == "handoff" for u in x["rescue"])
    earlier = old["relief"]["mission"] or {}
    prior = earlier.get("returned")
    person = t["id"] if t else None
    if t:
        require(person in a | z and ((person in z) == death), "unaccounted passenger")
    marks = {
        "n": 1,
        "secured": len(a),
        "unknownPeople": 4 - len(a) - len(z),
        "dead": len(z),
        "wizardDead": int("wizard" in z),
        "direct": len(mission.get("passengers", [])) == 2,
        "down": t is not None,
        "stable": bool(t and t["final"][2]),
        "revived": bool(t and t["final"][0]),
        "deadAfter": bool(death),
        "transferred": handoffs,
        "additionalSafe": len(a - b),
        "noLongerSafe": len(b - a),
        "fewerDeaths": len(z) < len(d),
        "moreDeaths": len(z) > len(d),
        "delivered": r["vane"] is True,
        "open": r["vane"] is None,
        "confirmedBefore": old["vane"] is True,
        "knownDeadBefore": len(d),
        "outsideBefore": len(b),
        "newDelivery": r["vane"] is True and old["vane"] is not True,
        "lostDelivery": r["vane"] is not True and old["vane"] is True,
        "firstActionChanged": bool(t and (prior is None or prior > t["at"])),
        "paid": sum(p[3] > 0 for p in r["paid"]) + len(r["battle"]["shields"]),
        "choicesDiffer": alternative["relief"]["mission"] != r["relief"]["mission"],
    }
    return (
        {k: int(v) for k, v in marks.items()},
        {
            "passenger": person,
            "affirmed": t["permit"]["at"] if t else None,
            "atShore": t["at"] if t else None,
            "departureBefore": prior,
            "availableBefore": "|".join(sorted(b)),
            "available": "|".join(sorted(a)),
            "handoverEnd": t["settled"] if t else None,
            "trace": digest(r),
        },
    )


def render(index, data):
    batches = match(index, data)
    seen, drift = dice.scan(
        {
            **data,
            **{
                m
                + "-control": [
                    z for (_, _, k), (_, r, z) in rows.items() if k == "first"
                ]
                for m, rows in batches.items()
            },
        },
        True,
    )
    require(not drift, "combat roll offset")

    def check(mode, key, item):
        audit.check(mode, *item)

    selected = grid.choose(batches, check)
    rows = []
    counts = defaultdict(Counter)
    stream = defaultdict(dict)
    patients = []
    for mode, batch in batches.items():
        if mode in selected["quarantined"]:
            continue
        for (block, seed, order), (_, r, old) in batch.items():
            other = batch[block, seed, "awake" if order == "first" else "first"][1]
            facts, fields = details(r, old, other)
            rows.append(
                dict(
                    grid=mode, block=block, seed=seed, priority=order, **facts, **fields
                )
            )
            for panel in (block, "all"):
                counts[mode, panel, order].update(facts)
            trip = r["shore"]["trip"]
            if not trip:
                continue
            ordinal = Counter()
            for event in r["shore"]["rescue"]:
                if event["kind"] == "handoff":
                    continue
                person = event["by"]
                if event["kind"] == "death":
                    key = seed, trip["id"], "death", person, event["round"]
                    die = event["die"]
                else:
                    ordinal[person] += 1
                    key = seed, trip["id"], "medicine", person, ordinal[person]
                    die = event["check"]
                witness = stream[key]
                require(
                    (mode, order) not in witness
                    and (not witness or set(witness.values()) == {die}),
                    "shifted shore roll",
                )
                witness[mode, order] = die
                patients.append(
                    {
                        "grid": mode,
                        "priority": order,
                        "seed": seed,
                        "patient": trip["id"],
                        "by": person,
                        "kind": event["kind"],
                        "index": key[-1],
                        "at": event["at"],
                        "die": die,
                    }
                )
    table = []
    for (mode, panel, order), v in sorted(counts.items()):
        require(
            v["n"]
            == {
                "all": 320,
                "replication": 128,
                "fresh": 64,
                "confirmation": 64,
                "new-signal": 64,
            }[panel]
            and v["down"] == v["stable"] + v["deadAfter"] + v["revived"]
            and v["delivered"]
            == v["confirmedBefore"] + v["newDelivery"] - v["lostDelivery"]
            and v["secured"] + v["unknownPeople"] + v["dead"] == 4 * v["n"],
            "unbalanced outcomes",
        )
        table.append(dict(grid=mode, block=panel, priority=order, **v))
    chance = []
    for mode, group in batches.items():
        if mode in selected["quarantined"]:
            continue
        for priority in trials.PRIORITIES:
            subset = [v[1] for k, v in group.items() if k[2] == priority]
            one, two = odds.estimate(subset)
            total = counts[mode, "all", priority]
            chance.append(
                {
                    "grid": mode,
                    "priority": priority,
                    "n": total["down"],
                    "actual": total["stable"] + total["revived"],
                    "guard": one,
                    "both": two,
                }
            )
    files = {
        "checks.csv": csv(chance),
        **archive.collect(data),
        "inputs.json": encode(index),
        "cases.csv": csv(rows),
        "groups.csv": csv(table),
        "care.csv": csv(patients),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": selected,
            "comparison": seen,
            "records": len(rows),
            "sharedCareRolls": sum(len(v) > 1 for v in stream.values()),
            "events": len(patients),
            "parent": sha((previous.PUBLIC / "summary.json").read_bytes()),
            "programs": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "shore_report.py",
                    "shore_check.py",
                    "shore_odds.py",
                    "backup_battle.py",
                    "backup_audit.py",
                    "grid_policy.py",
                )
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    result = render(
        json.loads((path / "inputs.json").read_bytes()), archive.restore(path)
    )
    require(
        set(result) == {f.name for f in path.iterdir()}
        and all((path / n).read_bytes() == v for n, v in result.items()),
        "changed clinical course",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external output required",
        )
        products = render(*read(work))
        for name, b in products.items():
            write(out / name, b)
        meta = json.loads(products["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["records"], meta["sharedCareRolls"], meta["events"])
