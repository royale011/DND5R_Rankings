"""Standalone, signed L27 comparison. No dependency on a user's rating sliders."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from itertools import product
from math import isclose, isfinite

from .storage import ROOT, checksum

DIRECTORY = ROOT / "docs/work-notes/recovery-20261219"
SAMPLES = {"rounds": 1716, "mirror": 1144}
GRIDS = ("square", "alternating")
PLANS = ("restDivine", "restStone", "stone")
ORDERS = ("together", "walk", "injuries", "solo", "duo", "trio", "portal")
MEASURES = ("delivered", "returned", "outside", "selfSafe", "otherSafe")
CLASSES = ("Bard", "Wizard")


def dataset(directory=DIRECTORY):
    audit = json.loads((directory / "audit.json").read_bytes())
    if (
        audit["formal"] is not False
        or audit["weightChange"] is not False
        or audit["openings"] != SAMPLES
        or audit["maps"] != {"primary": "square", "quarantined": {}}
    ):
        raise ValueError("recheck conditional study")
    files = {k: (n, h) for k, n, h in audit["files"]}

    def rows(label):
        key = label + ".csv.gz"
        path = directory / key
        n, h = files[key]
        if checksum(path) != h:
            raise ValueError("changed study: " + label)
        with gzip.open(path, "rt", encoding="utf-8-sig") as stream:
            cells = list(csv.DictReader(stream))
        if len(cells) != n:
            raise ValueError("partial results")
        return cells

    def ident(row):
        if int(row.get("n", SAMPLES[row["sample"]])) != SAMPLES[row["sample"]]:
            raise ValueError("changed denominator")
        return tuple(row[k] for k in ("sample", "mode", "plan", "choice"))

    expected = set(product(SAMPLES, GRIDS, PLANS, ORDERS))
    readings = {}
    for r in rows("net"):
        if r["metric"] not in MEASURES:
            continue
        key = (*ident(r), r["metric"], r["identity"])
        point, ref, average, low, high = (float(r[k]) for k in ("net", "ref", "mean", "low", "high"))
        if (
            key in readings
            or not all(map(isfinite, (point, ref, average, low, high)))
            or not (
                isclose(average, point + ref, abs_tol=1e-8)
                and low <= point <= high
                and 0 <= average <= 100
                and 0 <= ref <= 100
            )
        ):
            raise ValueError("unidentified result")
        readings[key] = [point, ref, average, low, high]
    if set(readings) != set(product(SAMPLES, GRIDS, PLANS, ORDERS, MEASURES, CLASSES)):
        raise ValueError("missing arm")
    people = defaultdict(Counter)
    for r in rows("exposure"):
        if r["base"] != "together" or r["side"] != "entry":
            continue
        key = ident(r)
        v = {k: int(r[k]) for k in ("people", "cases", "priorDead", "nowDead", "priorSafe", "nowSafe")}
        if key not in expected or not (
            v["cases"] <= v["people"]
            and v["priorDead"] + v["priorSafe"] <= v["people"]
            and v["nowDead"] + v["nowSafe"] <= v["people"]
        ):
            raise ValueError("unpaired person")
        people[key].update(v)
    result = {}
    for key in sorted(expected):
        item = {}
        for metric in MEASURES:
            a, b = (readings[*key, metric, k] for k in CLASSES)
            if a[1] != b[1]:
                raise ValueError("two references")
            item[metric] = [[round(z, 6) for z in row] for row in (a, b)]
        item["entry"] = dict(people[key])
        result["/".join(key)] = item
    return result
