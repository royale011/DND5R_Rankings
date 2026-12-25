"""One-to-one reconciliation of all L13 roster positions. Keep each experimental release separate."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import (
    arsenal_report,
    expedition_report,
    opening_review,
    resolution_check,
    review_scope,
)
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import companion_report
else:
    import companion_report


PUBLIC = ROOT / "docs/work-notes/level13-readiness-20261226"
A = opening_review.PUBLIC
B = expedition_report.PUBLIC
C = arsenal_report.PUBLIC
D = resolution_check.PUBLIC
E = review_scope.PUBLIC


def additional(folder):
    traces = defaultdict(list)
    with lzma.open(folder / companion_report.TAPE) as f:
        cards = json.loads(next(f))
        names = {i: key[0] for i, _hand, key, _mode, _mass, _gear in cards}
        for tag, _order, _trio in opening_review.probe.draws():
            seed, _s, items, _p, _post = json.loads(next(f))
            require(seed == tag, "unmatched opening")
            for i, h, arm, values, load, both in items:
                if arm == "ordinary":
                    for g, _ready, _pin, reg, frame, num in both:
                        traces[names[i], g].append(
                            (reg[0], reg[1], num, digest([reg, frame]))
                        )
        require(not f.read(1), "too many openings")
    parent = "base:Gunslinger/ValdaGunslinger"
    rows = []
    for k in names.values():
        if k.startswith("base:"):
            continue
        v = {"identity": k, "parent": parent, "rankEligible": False}
        for g in opening_review.GRIDS:
            a = traces[k, g]
            b = traces[parent, g]
            require(len(a) == len(b) == 572, "partial trace")
            v.update(
                {
                    g + "_" + key: sum(fn(x, y) for x, y in zip(a, b, strict=True))
                    for key, fn in (
                        ("plus", lambda x, y: max(0, x[2] - y[2])),
                        ("minus", lambda x, y: max(0, y[2] - x[2])),
                        ("changedPeople", lambda x, y: int(x[0] != y[0])),
                        ("changedDead", lambda x, y: int(x[1] != y[1])),
                        ("changedRecords", lambda x, y: int(x != y)),
                    )
                }
            )
        v.update(
            equalTotals=int(
                all(v[g + "_plus"] == v[g + "_minus"] for g in opening_review.GRIDS)
            ),
            everyCount=int(
                all(
                    not (v[g + "_plus"] or v[g + "_minus"])
                    for g in opening_review.GRIDS
                )
            ),
            samePeople=int(
                all(not v[g + "_changedPeople"] for g in opening_review.GRIDS)
            ),
            sameRecord=int(
                all(not v[g + "_changedRecords"] for g in opening_review.GRIDS)
            ),
        )
        rows.append(v)
    return rows


def panel(folder):
    template = data(A / "admission.csv")
    official = {(r["identity"], r["variant"]): r["role"] for r in template}
    (header,) = [
        x for x in data(E / "bank.csv") if x["key"] == "pyarados" and x["level"] == "13"
    ]
    required = Counter(
        {
            key: int(header[name])
            for name, key in (
                ("base", "base"),
                ("subclass", "subclass"),
                ("fixed", "build"),
            )
        }
    )
    require(
        len(official) == len(template) == int(header["total"]) + 1
        and Counter(official.values()) == required + Counter(replacement=1),
        "wrong roster or tier",
    )
    fields = {}
    for path, tag, attr, method in (
        (A / "road.csv.gz", "starter", "kit", "base"),
        (B / "groups.csv", "extra", "arm", "packed"),
        (C / "parties.csv", "tools", "arm", "issued"),
        (folder / "cohorts.csv", "last", "arm", "ordinary"),
    ):
        for row in data(path):
            if row[attr] != method or row.get("batch", "all") != "all":
                continue
            k = row["identity"], row.get("variant", "")
            code = k, row["grid"]
            require(
                k in official
                and code not in fields
                and row["rankEligible"] == "False"
                and int(row["n"]) == 572
                and sum(int(row[v]) for v in ("first", "dead", "unknown")) == 1716,
                "wrong or missing coverage",
            )
            fields[code] = (tag, row)
    prior = data(D / "seats.csv")
    extra = additional(folder)
    survey = {z["identity"]: z for z in prior + extra}
    require(
        len(survey) == len(prior) + len(extra) == required["subclass"],
        "unpaired subclass",
    )
    entries = []
    sums = defaultdict(Counter)
    for k, role in official.items():
        z = survey.get(k[0])
        require(bool(z) == (role == "subclass"), "ambiguous role")
        row = {"identity": k[0], "variant": k[1], "role": role}
        for g in opening_review.GRIDS:
            tag, t = fields.pop((k, g))
            require(row.setdefault("study", tag) == tag, "crossed treatment")
            for key in ("first", "unknown", "dead"):
                row[g + "_" + key] = int(t[key])
        name = resolution_check.identity((k[0], role, k[1]))
        if z is not None:
            require(
                (z["parent"], "") in official and official[z["parent"], ""] == "base",
                "unknown parent",
            )
            for label in ("equalTotals", "everyCount", "samePeople", "sameRecord"):
                sums[name][label] += int(z[label])
            sums[name]["n"] += 1
        for label in ("equalTotals", "everyCount", "samePeople", "sameRecord"):
            row[label] = int(z[label]) if z else ""
        row["rankEligible"] = False
        entries.append(row)
    require(not fields, "extra runner")
    checked = {(v["identity"], v["variant"]): v for v in entries}
    for code, z in survey.items():
        for g in opening_review.GRIDS:
            col = g + "_first"
            require(
                checked[code, ""][col] - checked[z["parent"], ""][col]
                == int(z[g + "_plus"]) - int(z[g + "_minus"]),
                "different exposure",
            )
    return {
        "readiness": entries,
        "new": extra,
        "parents": [
            {"class": k, **v, "rankEligible": False} for k, v in sorted(sums.items())
        ],
    }


def receipt(folder):
    pins = (
        A / "admission.csv",
        A / "road.csv.gz",
        B / "groups.csv",
        C / "parties.csv",
        D / "seats.csv",
        folder / "cohorts.csv",
        folder / companion_report.TAPE,
        E / "bank.csv",
        Path(__file__),
    )
    return {"rankEligible": False, "sources": [sha(p.read_bytes()) for p in pins]}


def publish(folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    tables = panel(folder)
    out.mkdir()
    (out / "evidence.json").write_bytes(
        encode(
            receipt(folder)
            | {"tables": [save(out, k, rows) for k, rows in tables.items()]}
        )
        + b"\n"
    )


def verify(out=PUBLIC, folder=companion_report.PUBLIC):
    manifest = json.loads((out / "evidence.json").read_bytes())
    files = manifest.pop("tables")
    require(manifest == receipt(folder), "unmatched input")
    tables = panel(folder)
    for (k, v), (name, n, h) in zip(tables.items(), files, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == h
            and data(out / name) == [{k: str(x) for k, x in r.items()} for r in v],
            "different readiness",
        )
    return len(tables["readiness"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
