"""Audit signed historical arms independently of execution time."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

import batch
import bench
import change
import dependencies as dep
import observations
import play
import publish

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

PREVIOUS = ROOT / "docs/work-notes/scope-20261228"


def original(day):
    saved = json.loads(lzma.decompress((PREVIOUS / (day + ".json.xz")).read_bytes()))
    data = {(r[0], tuple(r[1])): r for r in saved["all"]}
    require(len(data) == publish.N[day], "original grid")
    return data, saved["meta"]["cards"]


def gather(root, f):
    start = play.read(f / "catalog.json")
    near = {j for ids, _ in bench.tasks("3A") for j in ids}
    old, _ = original("3A")
    notes = []
    full = 0
    for (i, c), row in old.items():
        focus = c[0] == c[2] == 0
        if not (focus or change.affected(c)):
            continue
        folder = root / ("ref-3A" if focus else "revised")
        x = observations.extract(batch.file(folder, i, c), i, c, "3A", "team", start)
        if not change.affected(c):
            require(tuple(x[2:]) == tuple(row[2:]), ("unchanged seat", i, c))
            full += 1
        else:
            notes.append(x)
    require(full == 128 and len(notes) == 3840 and len(near) == 32, "wrong cohorts")
    return notes


def validate(new):
    old, table = original("3A")
    current = old.copy()
    changes = {}
    for i, c, h, v, o, end, t, g, s in new:
        z = i, tuple(c)
        require(z in old and change.affected(c) and z not in changes, "invalid hand")
        key = ("both" if c[1] in (2, 5) else "warlock") if c[2] in (2, 5) else "cleric"
        previous = old[z]
        after = [i, c, h, v, o, end, t, g, s]
        changes[z] = (key, previous, after)
        current[z] = after
    require(
        len(changes) == 3840
        and all((z in changes) == change.affected(z[1]) for z in old),
        "missing change",
    )
    # Re-check the earlier scopes and their original weights after fixing
    # the ability modifier. The independent receipts do not become owners.
    for ids in batch.cases("3A"):
        for group in dep.group(table, "3A", ids, "team"):
            for i in ids:
                require(
                    len({digest(observations.normal(current[i, c])) for c, w in group})
                    == 1,
                    "reopen partition",
                )
    for i in range(500, 516):
        for hand in batch.hands("3A", i):
            a, b = current[i, hand], current[i + 56, hand]
            require(
                a[5] == b[5] and a[6] == b[6] and a[8] == b[8],
                "deployment or personal balance changed",
            )
    totals = []
    for who in ("cleric", "warlock", "both", "any", "fixed"):
        count = Counter()
        for (i, c), (key, b, a) in changes.items():
            if who == "fixed":
                if c[0] or c[2]:
                    continue
            elif who not in ("any", key):
                continue
            count.update(
                n=1,
                mechanics=int(a[2] != b[2]),
                payments=int(a[7] != b[7]),
                personal=int(a[8] != b[8]),
                changed=int(a[5][3:5] != b[5][3:5]),
                better=int(a[5][3] > b[5][4]),
                worse=int(a[5][4] < b[5][3]),
                deathCountChanged=int(a[5][2] != b[5][2]),
                deaths=a[5][2] - b[5][2],
                map=a[5][1] - b[5][1],
            )
        totals.append({"whoseModifier": who, **count, "rankEligible": False})
    weights = []
    for tag, arms in (("before", old), ("after", current)):
        weights.extend(
            {"version": tag, **r} for r in publish.weights("3A", arms, table)
        )
    return totals, weights, current


if __name__ == "__main__":
    j, cache = map(Path, sys.argv[1:])
    rows = gather(j, cache)
    (j / "corrected.xz").write_bytes(lzma.compress(encode(rows), preset=2))
    sums, weights, _ = validate(rows)
    print(sums, weights, flush=True)
