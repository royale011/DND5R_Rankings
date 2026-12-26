"""Readable point-and-range diagnostics, deliberately outside the signed ranking model."""

import csv
import gzip
import json
from fractions import Fraction
from math import fsum, isclose

from .storage import ROOT, checksum

DIRECTORY = ROOT / "docs/work-notes/choices-20261219"
NAMES = {
    "Bard/recover": "恢复",
    "Bard/control": "控场",
    "Wizard/pressure": "为近战控场",
    "Wizard/damage": "伤害",
    "Wizard/safety": "防护与探索",
}
ENDS = {"cage": "力场监牢", "travel": "传送术", "both": "两道都选"}


def dataset(directory=DIRECTORY):
    index = json.loads((directory / "audit.json").read_bytes())
    if index["eligible"] is not False or index["changesWeights"] is not False:
        raise ValueError("expected a non-rating panel")
    sources = {f: (n, h) for f, n, h in index["files"]}

    def rows(file):
        n, h = sources[file]
        path = directory / file
        if checksum(path) != h:
            raise ValueError("changed observations")
        with (gzip.open if file.endswith(".gz") else open)(path, "rt", encoding="utf-8-sig") as fp:
            data = list(csv.DictReader(fp))
        if len(data) != n:
            raise ValueError("missing readings")
        return data

    records = rows("weights.csv")
    cards = []
    weights = {}
    for r in records:
        path = r["path"]
        role, choice = path.rsplit("/", 1)
        if path in weights:
            raise ValueError("duplicate representative")
        weights[path] = Fraction(r["share"])
        cards.append([path, NAMES[role], ENDS[choice], r["share"]])
    for cls in ("Bard", "Wizard"):
        if sum(r for k, r in weights.items() if k.startswith(cls + "/")) != 1:
            raise ValueError("wrong class share")
    options = {}
    for r in rows("estimates.csv.gz"):
        if r["batch"] != "0":
            continue
        name = address(r)
        if name is None:
            continue
        entry = options.setdefault(name, {})
        cls = r["class"]
        if cls in entry:
            raise ValueError("duplicate scope")
        entry[cls] = [float(r[n]) for n in ("point", "low", "high")]
    for r in rows("individual.csv.gz"):
        if r["batch"] != "0":
            continue
        name = address(r)
        if name is None:
            continue
        rates = options[name].setdefault("paths", {})
        if r["path"] in rates:
            raise ValueError("duplicate path")
        rates[r["path"]] = float(r["net"])
    for entry in options.values():
        rates = entry["paths"]
        if rates.keys() != weights.keys():
            raise ValueError("missing ordinary selection")
        for cls in ("Bard", "Wizard"):
            active = {k: v for k, v in rates.items() if k.startswith(cls + "/")}
            derived = [
                fsum(v * float(weights[k]) for k, v in active.items()),
                min(active.values()),
                max(active.values()),
            ]
            if any(not isclose(v, w, abs_tol=1e-10) for v, w in zip(derived, entry[cls], strict=True)):
                raise ValueError("default differs from signed weights")
        a, b = entry["Bard"], entry["Wizard"]
        if any(
            not isclose(v, w, abs_tol=1e-10)
            for v, w in zip([a[0] - b[0], a[1] - b[2], a[2] - b[1]], entry["difference"], strict=True)
        ):
            raise ValueError("unpaired spread")
    return {"cards": cards, "panels": options}


def address(r):
    scope, group, case, sample, mode, metric = [
        r[k] for k in ("scope", "group", "plan", "sample", "mode", "metric")
    ]
    if (
        scope in ("level", "tier")
        and mode == "paired"
        and metric == "score"
        and sample in ("first", "confirm", "large")
    ):
        return f"{scope}/{group}/{sample}"
    if sample != "all":
        return None
    if scope == "station" and metric == "delivery":
        return f"{scope}/{case}/{mode}"
    if scope == "resume" and metric in ("delivered", "returned", "arrived"):
        return f"{scope}/{metric}/{case}/{mode}"
    return None
