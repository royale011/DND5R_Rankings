"""Verify independent handoffs and compare the same subclass switch under two distinct paid builds."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import ability_outcomes as study
from strength.adventure import ability_paths as routes
from strength.adventure import ability_review as registry
from strength.adventure import ability_summary as summary
from strength.adventure import spear_trials as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = registry.PUBLIC.parent / "spear-pair-20261226"
TAPE = "trial.jsonl.xz"
FIELDS = (
    "initial",
    "shots",
    "thrownHits",
    "hits",
    "fresh",
    "consumed",
    "proficiency",
    "onThrow",
)


def armory(log, room, quantity, enabled):
    t = Counter(log)
    require(
        set(t) <= set(FIELDS)
        and "initial" in log
        and all(type(x) is int and x >= 0 for x in log.values())
        and t["initial"] == quantity
        and t["onThrow"] <= t["thrownHits"] <= t["shots"] <= quantity
        and t["thrownHits"] <= t["hits"]
        and t["fresh"] <= t["consumed"] <= t["hits"]
        and t["onThrow"] <= t["proficiency"] <= t["hits"]
        and (enabled or not t["proficiency"]),
        f"wrong weapon spend: {room}",
    )
    return quantity - t["shots"]


def party(arm, seat, raw, people):
    z, paths, logs, series = raw
    enabled = arm == "enabled"
    require(
        {"trail", "den"} <= logs.keys() <= {"trail", "den", "mouth", "station"}
        and ("station" in logs) == bool(series),
        "unregistered combat",
    )
    for first, second in (("trail", "station"), ("den", "mouth")):
        remaining = armory(logs[first], first, trial.pair.LOAD["Spear"], enabled)
        if second in logs:
            armory(logs[second], second, remaining, enabled)
        if second == "station" and series:
            require(series[0][2] == logs["station"], "wrong first contact")
            for _, _, entry in series:
                armory(entry, second, remaining, enabled)
    _, scores, _ = study.episodes(
        "reserve", "off", z, {}, seat, [[h, t, None] for h, t, _ in series]
    )
    results = {}
    for n in summary.REPEATS:
        row = study.field(scores, n)
        row["active"] = int(
            any(
                t.get("proficiency")
                for t in [logs["trail"], *(p[2] for p in series[:n])]
            )
        )
        results["road", n] = row
    for kind, v, who in zip(
        study.AREAS[1:], study.paired.validate_modes(paths), people, strict=True
    ):
        row = study.colossus(v, who)
        row["active"] = int(
            any(logs.get(site, {}).get("proficiency") for site in ("den", "mouth"))
        )
        results[kind, 1] = row
    return results


def count_contacts(counters, g, arm, row):
    for site, t in row[2].items():
        entries = [t] if site != "station" else [p[2] for p in row[3]]
        count = counters[g, arm, site]
        for entry in entries:
            count.update(entry)
            count["contacts"] += 1
            count["activated"] += int(bool(entry.get("proficiency")))
            count["depleted"] += int(entry["initial"] == 0)


def pair(before, after, base):
    current = Counter()
    for k in (
        "first",
        "losses",
        "unresolved",
        "arrived",
        "finish",
        "lower",
        "upper",
        *study.FIELDS,
    ):
        if k not in before:
            continue
        current[k + "Base"] = before[k]
        current[k + "Active"] = after[k]
        current[k + "Gain"] = max(0, after[k] - before[k])
        current[k + "Loss"] = max(0, before[k] - after[k])
    current.update(
        starts=1,
        activated=after["active"],
        better=int(before["lower"] < after["lower"]),
        worse=int(before["lower"] > after["lower"]),
        change=after["lower"] - before["lower"],
        reserve=base["lower"],
        lifeChanges=int(any(after[k] != before[k] for k in study.FIELDS)),
    )
    require(after["active"] or before == after, "unpaid advantage")
    return current


def compute(out):
    totals = defaultdict(Counter)
    contacts = defaultdict(Counter)
    paths = defaultdict(Counter)
    with (
        lzma.open(out / TAPE) as trace,
        lzma.open(registry.PUBLIC / study.OPEN) as plan,
        lzma.open(study.PRIOR[2]) as ref,
    ):
        for j, (seed, order, _) in enumerate(trial.test.pilot.draws()):
            a, seat, load, states = json.loads(next(trace))
            b, slot, old = json.loads(next(plan))
            c, where, _, reserve = json.loads(next(ref))
            original = next(t[3] for t in old if t[0] == "viking")
            require(
                seed == a == b == c
                and seat == slot == where == order.index(0)
                and [k[0] for k in states] == list(study.GRIDS)
                and load[0] >= 0
                and load[1] - original[1]
                == 15000 + 8122 - trial.pair.purchase()["weight"]
                and load[2:] == original[2:],
                "mismatched supplies",
            )
            states_seen = []
            for ig, (g, arms) in enumerate(states):
                require(
                    len(arms) == 3 and arms[0][:3] == arms[1][:3] and not arms[1][3],
                    "not matched",
                )
                before = party(
                    "parent",
                    slot,
                    arms[0],
                    study.exit_confirm.identities(
                        "spears", seed, slot, "parent", "", g, arms[0][1]
                    ),
                )
                after = party(
                    "enabled",
                    slot,
                    arms[2],
                    study.exit_confirm.identities(
                        "spears", seed, slot, "enabled", "", g, arms[2][1]
                    ),
                )
                ends = []
                for result, sample in ((before, arms[0]), (after, arms[2])):
                    entry = result["road", study.N]
                    ends.append(
                        routes.endpoint({**entry, "passable": sample[0][0][10]})
                    )
                difference = routes.compare(
                    before["road", study.N], after["road", study.N]
                )
                states_seen.append((g, tuple(ends), difference))
                paths[g, "own", *ends].update(difference)
                for arm, t in zip(
                    ("parent", "enabled"), (arms[0], arms[2]), strict=True
                ):
                    count_contacts(contacts, g, arm, t)
                inputs = next(k[4][ig] for k in old if k[0] == "reserve")
                require(
                    inputs[:2] == [g, "off"]
                    and reserve[ig][0] == g
                    and inputs[2] == reserve[ig][2][0],
                    "different reserve",
                )
                field = [study.proof(t, seat) for t in reserve[ig][2]]
                require(
                    len(field) == (study.N if field[0]["arrived"] else 1),
                    "uncounted reserve",
                )
                people = study.exit_confirm.identities(
                    "cards", seed, slot, "reserve", "off", g, inputs[3]
                )
                giant = [
                    study.colossus(a, b)
                    for a, b in zip(
                        study.paired.validate_modes(inputs[3]), people, strict=True
                    )
                ]
                for (mission, n), x in before.items():
                    refact = (
                        study.field(field, n)
                        if mission == "road"
                        else giant[study.AREAS.index(mission) - 1]
                    )
                    score = pair(x, after[mission, n], refact)
                    for batch in ("all", "a" if j < 286 else "b"):
                        totals[g, mission, n, batch].update(score)
            stable = states_seen[0][1] == states_seen[1][1]
            for g, ends, delta in states_seen:
                paths[
                    g, "paired", *(ends if stable else ("changed", "changed"))
                ].update(delta)
        require(not any(f.read(1) for f in (trace, plan, ref)), "extra pair")
    dex = {
        (r["grid"], r["mission"], int(r["repeat"]), r["batch"]): r
        for r in data(registry.PUBLIC / "weapons.csv")
        if r["before"] == "long" and r["after"] == "mastery"
    }
    rows = []
    keys = sorted(set().union(*(t.keys() for t in totals.values())))
    for k, t in sorted(totals.items()):
        g, m, n, batch = k
        cover = dex[k]
        require(
            t["starts"] == int(cover["starts"])
            and t["change"] == t["lowerActive"] - t["lowerBase"]
            and t["better"] + t["worse"] <= t["activated"],
            "wrong point",
        )
        rows.append(
            {
                "grid": g,
                "mission": m,
                "repeat": n,
                "batch": batch,
                "scale": int(cover["scale"]),
                "dexChange": int(cover["lowerAfter"]) - int(cover["lowerBefore"]),
                **{key: t.get(key, "") for key in keys},
                "rankEligible": False,
            }
        )
    sites = [
        {
            "grid": g,
            "arm": arm,
            "site": q,
            **{k: t[k] for k in (*FIELDS, "contacts", "activated", "depleted")},
            "rankEligible": False,
        }
        for (g, arm, q), t in sorted(contacts.items())
    ]
    for grid in study.GRIDS:
        total = totals[grid, "road", study.N, "all"]
        for view in ("own", "paired"):
            rollup = Counter()
            for (g, kind, *_), t in paths.items():
                if grid == g and view == kind:
                    rollup.update(t)
            require(
                rollup["starts"] == 572
                and rollup["delta"] == total["change"]
                and rollup["dead"] == total["deadActive"] - total["deadBase"]
                and rollup["saved"]
                == sum(
                    total[f + "Active"] - total[f + "Base"]
                    for f in ("selfSafe", "friends")
                ),
                "unmatched survival audit",
            )
    parts = [
        {"grid": g, "group": label, "before": u, "after": v, **t, "rankEligible": False}
        for (g, label, u, v), t in sorted(paths.items())
    ]
    return {"comparison": rows, "costs": sites, "paths": parts}


def stamp(out):
    _, giant = trial.test.bridge.site.engine.base.end.full.verify_geometry()
    base = study.day.measurement()
    halls = study.rules.battle.verify_maps()
    decision = [base, halls, giant]
    require(
        all(not q["quarantined"] and q["primary"] == "square" for q in decision),
        "apply the full-batch distance review before publishing",
    )
    return {
        "distance": decision,
        "rankEligible": False,
        "trial": trial.stamp(),
        "script": sha(Path(__file__).read_bytes()),
        "parent": sha((registry.PUBLIC / "evidence.json").read_bytes()),
        "records": sha((out / TAPE).read_bytes()),
    }


def publish(source, out):
    require(
        (source / "inputs.txt").read_bytes() == encode(trial.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "verified data only",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((source / f"{j}.json").read_bytes() + b"\n")
    receipts = [save(out, k, z) for k, z in compute(out).items()]
    (out / "evidence.json").write_bytes(
        encode(stamp(out) | {"tables": receipts}) + b"\n"
    )


def verify(folder=PUBLIC):
    basis = json.loads((folder / "evidence.json").read_bytes())
    rows = basis.pop("tables")
    require(encode(basis) == encode(stamp(folder)), "changed evidence")
    for (k, v), (name, n, h) in zip(compute(folder).items(), rows, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name) == [{a: str(b) for a, b in t.items()} for t in v],
            "wrong table",
        )
    return sum(r[1] for r in rows)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
