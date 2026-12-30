"""Fold an explicit station-only patch into its original population. Leave all old evidence intact."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import care_revision as trial
from linked13 import LIFE
from support_check import MASS, open_run, read, table
from support_report import ordered, profile_trace
from support_trial import sha

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

D = trial.D
COMPARE = (
    "delivered",
    "earned12",
    "dead",
    "safe",
    "protected",
    "leftBeforeFort",
    "arrived",
    "acquired",
)
PAIR = ("atRisk", "heroDown", "allyDown", "delivered", "everUp", "anyTurn")


def update(store, j, grid, credit, z, linked, ref):
    totals, pairs, changes = store
    for batch in ("all", str(1 + j // 286)):
        v = totals["care", grid, "station", LIFE, batch]
        v["starts"] += credit
        for field, num in z.items():
            v[field] += credit * num
    for m in PAIR:
        pairs["care", grid, "station", LIFE, m][f"{int(z[m])}{int(ref[m])}"] += credit
    c = changes["treatment", grid, "station", LIFE]
    c["denominator"] += credit
    for k in COMPARE:
        d = z[k] - linked[k]
        if d:
            label = k + ("More" if d > 0 else "Less")
            c[label] += credit
            c[label + "Units"] += credit * abs(d)


def overlay(primary, old, new):
    index = {tuple(r[:-1]): Counter(r[-1]) for r in primary}
    require(
        len(index) == len(primary)
        and old.keys() == new.keys()
        and set(old) <= set(index),
        "ambiguous group",
    )
    for key, v in old.items():
        require(index[key] == v, "changed old reference")
        index[key] = new[key]
    return ordered(index)


def calculate(parent, linked, archive, out):
    study = read(archive / "revision.json")
    initial = read(D / "triage.json")
    prior = read(D / "triage-pairs.json")
    original = table(parent)
    other = table(linked)
    require(
        initial["inputs"][1:] == [other[3], original[3]]
        and study["source"]
        == dict(
            original=original[3],
            version=sha(Path(trial.support13.__file__)),
            program=sha(Path(trial.__file__)),
        )
        and study["seal"] == digest(study["source"])
        and not study["eligible"]
        and prior["basis"] == digest(initial)
        and original[0] == other[0]
        and original[1] == "care"
        and other[1] == "linked",
        "mismatched controls",
    )
    old, updated = (tuple(defaultdict(Counter) for _ in range(3)) for _ in range(2))
    revised = {tuple(r["point"]): r for r in study["records"]}
    require(len(revised) == len(study["records"]), "duplicate revision")
    scan, missed = trial.sweep(parent, original)
    require(scan == study["scan"] and set(missed) == set(revised), "incomplete scan")
    cells = read(D.parent / "transfer-20261230/life-cells.json")
    require(
        cells["mass"] == 60 * MASS
        and cells["roles"][1] == LIFE
        and not cells["formal"],
        "wrong denominator",
    )
    index = {(r[0], r[1]): r[6] for r in cells["data"] if r[2] == "station"}
    require(len(index) == 1144, "duplicate station")
    differences = []
    for j in range(572):
        src = open_run(parent, original, j)
        second = open_run(linked, other, j)
        previous = profile_trace(parent, j) if j in study["days"] else None
        amounts = defaultdict(Counter)
        for (k, i), (credit, oldvalue) in src.items():
            role, grid, scenario = k
            if role != LIFE or scenario != "station":
                continue
            require(credit == second[k, i][0], "different profile")
            ref = src[("Ref", grid, scenario), 0][1]
            control = second[k, i][1]
            case = (j, grid, i)
            fresh = oldvalue
            if case in revised:
                row = revised.pop(case)
                raw, steps = json.loads(
                    gzip.decompress((archive / f"{j}-{grid}-{i}.gz").read_bytes())
                )
                before, history = previous[k, i]
                require(
                    raw[:5] == before[:5]
                    and row["weight"] == credit
                    and digest([before, history]) == row["before"]
                    and digest([raw, steps]) == row["after"],
                    "unproven revision",
                )
                pos = row["seq"]
                trial.respect(history[pos], steps[pos], missed[case][0][1])
                require(
                    history[pos] == row["old"]
                    and steps[pos] == row["new"]
                    and history[: row["first"]] == steps[: row["first"]]
                    and history[row["first"]] != steps[row["first"]],
                    "unrelated action",
                )
                fresh = trial.measure(raw, steps, j, original[0])
                require(
                    not any(trial.room(e[5]) for e in steps if e[1] == "preserve")
                    and oldvalue == trial.measure(before, history, j, original[0])
                    and all(
                        fresh[m] - oldvalue[m] == row["delta"].get(m, 0)
                        for m in set(fresh) | set(oldvalue) | set(row["delta"])
                    ),
                    "wrong metrics",
                )
            for store, data, key in [(old, oldvalue, "base"), (updated, fresh, "new")]:
                update(store, j, grid, credit, data, control, ref)
                amounts[grid][key] += credit * data["earned12"] * 5
        for grid, v in amounts.items():
            require(v["base"] == index[j, grid], "score projection")
            if v["new"] != v["base"]:
                differences.append([j, grid, v["base"], v["new"]])
    require(
        not revised
        and all(
            v["starts"] == MASS * (572 if wave == "all" else 286)
            for (*_, wave), v in updated[0].items()
        ),
        "missing weight",
    )
    # The old selection comparison is concluded. Record its affected input cells
    # without replacing the inputs for a different holdout or a different task.
    lineage = dict(
        earlier=digest(initial),
        patch=digest(study),
        cellsBefore=digest(cells),
        lifeStationChanges=differences,
        cellScale=cells["mass"],
    )
    result = dict(
        eligible=False,
        unit=MASS,
        revision=lineage,
        totals=overlay(initial["totals"], old[0], updated[0]),
    )
    cross = dict(
        eligible=False,
        basis=digest(result),
        pairs=overlay(prior["pairs"], old[1], updated[1]),
        changes=overlay(prior["changes"], old[2], updated[2]),
    )
    out.mkdir()
    (out / "triage.json").write_bytes(encode(result))
    (out / "triage-pairs.json").write_bytes(encode(cross))
    print(
        len(result["totals"]), len(cross["pairs"]), len(cross["changes"]), differences
    )
    print(digest(result), digest(cross))


if __name__ == "__main__":
    calculate(*(Path(p) for p in sys.argv[1:]))
