"""The mine has a different mechanism: who sees the drop, who arrives, who can testify."""

import csv
import gzip
import lzma
import sys
from fractions import Fraction as F
from functools import cache
from pathlib import Path

from project import csv_bytes
from rotations import comparison

from strength.adventure import mine_groups as mg
from strength.adventure import mine_rotation as mr
from strength.adventure import watch_cycle as wc
from strength.adventure.chain_catalog import require

# Compare the first witness, a feasible hand-off, and the later recovery.
# The travel threshold is checked separately at both grid distances.
TRIALS = ("take", "pass", "follow", "mixed")


def run(where):
    groups = mr.decode((mg.PUBLIC / "projections.json").read_bytes())
    party = dict(mr.supports(groups))
    order = wc.sequence(wc.BATCHES[0])
    tests = [v for v in mr.board()[0] if v[1] == "reach"]
    require(len(tests) == 2 and {v[3] for v in tests} == {30, 35}, "different crossing")
    old = {}
    with gzip.open(mg.PUBLIC / "routes.csv.gz", "rt", encoding="utf-8-sig") as source:
        for r in csv.DictReader(source):
            if (
                r["team"] == "trios"
                and r["case"] == "reach"
                and r["role"] != "replacement"
            ):
                old[r["identity"], r["variant"], r["mode"]] = r
    evidence = []
    totals = []
    for mode, scenario, scene, feet in tests:

        @cache
        def vector(arm, team, feet=feet, scene=scene):
            result = [F() for _ in TRIALS]
            for cards, mass in mr.weighted((arm, *team)):
                vals = mr.evidence(cards, scene, feet)
                for j, name in enumerate(TRIALS):
                    result[j] += mass * vals[mg.CUES.index(name)]
            return tuple(result)

        @cache
        def full(arm):
            return tuple(vector(arm, party[trio]) for trio in order)

        control = full(groups[mr.BASE])

        @cache
        def gaps(arm, j, previous=control):
            return tuple(
                100 * (a[j] - b[j]) for a, b in zip(full(arm), previous, strict=True)
            )

        for j, name in enumerate(TRIALS):
            items = {}
            for (key, role, v), arm in groups.items():
                if role == "replacement":
                    continue
                rates = gaps(arm, j)
                require(
                    sum(rates) / 286 == 100 * F(old[key, v, mode][name + "Net"]),
                    "different full mine panel",
                )
                items[key, v] = rates
            require(len(items) == 565, "missing outcome")
            for method in ("26", "adaptive", "286"):
                rec, summary = comparison("mine-" + mode + "-" + name, method, items)
                totals.append(summary)
                evidence.extend(rec)
                print(
                    mode,
                    name,
                    method,
                    summary["reverse"],
                    summary["maxReversedPP"],
                    summary["missed"],
                    summary["extra"],
                    summary["pairReverse"],
                    summary["used"],
                    flush=True,
                )
    (where / "mine.csv").write_bytes(csv_bytes(totals))
    (where / "mine-cases.csv.xz").write_bytes(lzma.compress(csv_bytes(evidence)))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
