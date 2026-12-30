"""Rebuild the cumulative list of opposite movements without selecting a policy."""

import argparse
import csv
import gzip
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import margin_checks as exact
from . import margin_review as audit
from . import margin_sources as sources
from . import rescue_report
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import encode

EVIDENCE = ROOT / "docs/work-notes/adventure-policy-evidence"
PUBLIC = EVIDENCE / "margin-shelter-20261218"
HERE = Path(__file__).parent
ARCHIVE = "signs/4a-teams"
COLUMNS = audit.LABELS


def programs():
    return {
        f.name: sha(f.read_bytes())
        for f in [
            HERE / "marginal.py",
            HERE / "contribution.py",
            *HERE.glob("margin_*.py"),
        ]
    }


def crown(path):
    # The published aggregate is not an invitation to invent paired
    # openings. Retrieve the actual 4A paired records from its log.
    batches = defaultdict(dict)
    meta = json.loads(path.with_name("summary.json").read_bytes())
    snapshots = {}
    for scenario in ("ice", "learned"):
        name = scenario + ".json.gz"
        raw = path.with_name(name).read_bytes()
        snapshots[name] = sha(raw)
        require(snapshots[name] == meta["files"][name], "changed 4A evidence")
        for lane, b in json.loads(gzip.decompress(raw))[2]:
            q = b["input"]
            r = b["observation"]
            k = (
                q["mode"],
                "learned" if scenario == "learned" else q["policy"],
                lane,
                q["seed"],
            )
            side = q["control"]
            require(side not in batches[k], "repeated rescue")
            _, v = rescue_report.economics(q, r)
            batches[k][side] = audit.read(v["taskLow"], v["taskHigh"])
    cells = audit.Cells()
    for (mode, order, lane, seed), sides in batches.items():
        require(sides.keys() == {True, False}, "missing rescue control")
        cells.add(
            audit.Context("4A", "Cleric", "actual", mode, "all", "-"),
            (("order", order), ("message", lane)),
            seed,
            sides[False],
            sides[True],
        )
    return cells, snapshots


def catalog(inputs):
    lines = [["file", "use", "checksum", "header"]]
    keys = sorted({*sources.KEYS, ARCHIVE, *exact.SHEETS})
    require(
        set(keys) <= inputs.keys(),
        "missing registered tables: " + str(set(keys) - inputs.keys()),
    )
    for key, p in sorted(inputs.items()):
        raw = p.read_bytes()
        cols = raw.split(b"\n", 1)[0].decode("utf-8-sig").strip()
        header = set(cols.split(","))
        if key in exact.SHEETS:
            tag = "probability"
        elif key in sources.KEYS or key == ARCHIVE:
            tag = "paired"
        elif key.startswith(("coord/", "escape/", "outpost/", "pursuit/", "shelter/")):
            tag = "derived"
        elif {"seed", "reference"} <= header or (
            "seed" in header
            and any(
                x in header
                for x in ("control", "ref", "seat", "replacement", "substitute")
            )
        ):
            tag = "inspect"
        else:
            tag = "other"
        lines.append([key, tag, sha(raw), cols])
    return table(lines)


def audit_table(inputs):
    blobs = {}
    policy = {}
    tally = defaultdict(Counter)
    reasons = defaultdict(Counter)
    all_rows = []
    opposites = []
    for key in sorted({*sources.KEYS, ARCHIVE}):
        if key == ARCHIVE:
            cells, blobs = crown(inputs[key])
        else:
            cells = sources.parse(key, inputs[key])
        count = 0
        for r in audit.comparisons(key, cells):
            if not all_rows:
                all_rows.append(list(r))
                opposites.append(list(r))
            require(list(r) == all_rows[0], "different output keys")
            count += 1
            all_rows.append(list(r.values()))
            level = (
                "legacy"
                if key in sources.ARCHIVE
                else "current-study"
                if key == "shelter/contrasts"
                else "historical"
            )
            name = (level, key, r["day"], r["measure"], r["grid"], r["axis"])
            tally[name][r["direction"]] += 1
            if r["direction"].startswith("opposite"):
                opposites.append(list(r.values()))
                if r["day"] == "4D":
                    if any(
                        ".." in str(r[p + k])
                        for p in ("team", "ref")
                        for k in ("Pillar", "Exit", "Body")
                    ):
                        reasons[name]["interval"] += 1
                        continue
                    contributions = {
                        tag: number * (r["team" + tag] - r["ref" + tag])
                        for tag, number in [("Pillar", 85), ("Exit", 85), ("Body", 30)]
                    }
                    # Largest component of the gap moving in its own direction.
                    # This is an objective attribution, not a causal claim.
                    largest = (max if r["direction"] == "opposite-down" else min)(
                        contributions.values()
                    )
                    tags = "+".join(k for k, v in contributions.items() if v == largest)
                    reasons[name][tags] += 1
        policy[key] = {
            "cells": sum(len(t) for t in cells.data.values()),
            "comparisons": count,
            "excluded": dict(cells.excluded),
        }
    groups = [
        [
            "use",
            "source",
            "day",
            "measure",
            "grid",
            "factor",
            "n",
            *COLUMNS,
            "pillar",
            "exit",
            "body",
            "shared",
            "unfixedAttribution",
        ]
    ]
    for key, c in sorted(tally.items()):
        reason = reasons[key]
        require(set(c) <= set(COLUMNS), "unclassified direction")
        groups.append(
            [
                *key,
                c.total(),
                *[c[v] for v in COLUMNS],
                *[reason[t] for t in ("Pillar", "Exit", "Body")],
                sum(v for tag, v in reason.items() if "+" in tag),
                reason["interval"],
            ]
        )
    totals = {
        "scopes": policy,
        "comparisons": len(all_rows) - 1,
        "opposite": len(opposites) - 1,
        "otherLogs": blobs,
    }
    return totals, {
        "comparisons.csv.gz": gzip.compress(table(all_rows), compresslevel=6, mtime=0),
        "opposites.csv": table(opposites),
        "summary.csv": table(groups),
    }


def run(out=PUBLIC, create=False, inventory=False):
    require(
        not create or (not out.exists() and not out.resolve().is_relative_to(ROOT)),
        "external build only",
    )
    paths = sources.paths(EVIDENCE)
    if create:
        out.mkdir(parents=True)
    else:
        saved = json.loads((out / "summary.json").read_bytes())
        require(
            saved["rankEligible"] is False and saved["programs"] == programs(),
            "changed arithmetic",
        )
        # Read the sealed selection when new, independent trials are added.
        # --inventory explicitly requests a review of any later additions.
        names = {
            r["file"]
            for r in csv.DictReader(
                io.StringIO((out / "inventory.csv").read_text(encoding="utf-8-sig"))
            )
        }
        require(names <= paths.keys(), "missing historical table")
        if inventory:
            require(
                names == paths.keys(),
                "review additional tables " + str(sorted(paths.keys() - names)),
            )
        paths = {k: paths[k] for k in names}
    manifest = catalog(paths)
    probability, a = exact.report(paths)
    details, b = audit_table(paths)
    hashes = {}
    for filename, content in {"inventory.csv": manifest, **a, **b}.items():
        if create:
            write(out / filename, content)
        else:
            raw = (out / filename).read_bytes()
            if filename.endswith(".gz"):
                require(
                    gzip.decompress(content) == gzip.decompress(raw), "bad comparisons"
                )
                content = raw
            require(content == raw, "changed " + filename)
        hashes[filename] = sha(content)
    summary = {
        "rankEligible": False,
        "programs": programs(),
        "files": hashes,
        "tables": len(paths),
        "checks": probability,
        "paired": details,
    }
    if create:
        write(out / "summary.json", encode(summary))
    else:
        require(
            summary == saved
            and {p.name for p in out.iterdir()} == {"summary.json", *hashes},
            "changed registry",
        )
    print(
        len(paths),
        probability["conditions"],
        details["comparisons"],
        details["opposite"],
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--build", type=Path)
    p.add_argument("--inventory", action="store_true")
    args = p.parse_args()
    run(args.build or PUBLIC, args.build is not None, args.inventory)
