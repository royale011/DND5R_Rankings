"""Rebuild the accepted, non-scoring measurements from external run folders."""

import csv
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as output
from . import roles_exit as shaft
from . import secure_report as prior
from . import timely_more as other
from . import timely_return as escape
from . import timely_review as counts
from . import timely_trials as sample
from .chain_catalog import read, require
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
EVIDENCE = ROOT / "docs/work-notes/secure-20261219"
SOURCES = HERE / "timely_sources.json"
INPUTS = (
    "all",
    "unshared",
    "replay",
    "fresh",
    "giant",
    "invest",
    "follow",
    "estimate",
    "joint",
    "prepared",
    "returning",
)


def verify():
    prev = prior.verify()
    reg = json.loads(SOURCES.read_bytes())
    for name, h in reg["files"].items():
        require(sha((ROOT / name).read_bytes()) == h, "recheck prerequisite " + name)
    for name, key, h in reg["objects"]:
        require(digest(read(name, key)) == h, "recheck rule " + name + key)
    require(len({(f, k) for f, k, _ in reg["objects"]}) == len(reg["objects"]), "duplicate rule")
    require(
        reg["runs"].keys() == set(INPUTS) and reg["replication"] == prev["runs"]["replication"],
        "unlinked samples",
    )
    return reg


def build(paths, health, replication, folder, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(), "new external destination")
    reg = verify()
    jobs, _, maps, _ = sample.load(paths, health, "whole")
    modes, guard = sample.base.trials.day.fields()
    alt, mouth = shaft.maps()
    require(set(maps) == set(modes), "unexpected mode")

    def raw(tag):
        data = json.loads(
            ((replication if tag == "replication" else folder / tag) / "sums.json").read_bytes()
        )
        wanted = reg["replication"] if tag == "replication" else reg["runs"][tag]
        require(digest(data) == wanted, "changed run " + tag)
        return data

    tables = defaultdict(list)
    with (EVIDENCE / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"].extend(csv.DictReader(f))
    classes = [k for k, _ in jobs]
    distinct, arrivals = counts.census(raw("all"), raw("unshared"), classes, modes, tables)
    a, b = raw("replay"), raw("fresh")
    events = counts.panels("old", a, modes, tables, raw("replication"))
    events += counts.panels("new", b, modes, tables)
    giant = raw("giant")
    other.sentinel(giant, alt, tables)
    prepared = raw("prepared")
    other.preparation(prepared, paths[0], a, b, giant, modes, alt, tables)
    escape.report(raw("returning"), alt, prepared, tables)
    spending = raw("invest")
    follow = raw("follow")
    other.estimates(spending, follow, raw("estimate"))
    other.investment(spending, a, b, modes, tables)
    n = other.followup(follow, spending, tables)
    other.interaction(raw("joint"), a, b, spending, tables)
    out.mkdir()
    blob = gzip.compress(
        json.dumps(events, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(),
        compresslevel=7,
        mtime=0,
    )
    (out / "decisions.json.gz").write_bytes(blob)
    patients = gzip.compress(
        json.dumps(follow, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(),
        compresslevel=7,
        mtime=0,
    )
    (out / "patients.json.gz").write_bytes(patients)
    files = []
    for name, data in sorted(tables.items()):
        require(data and all(r.keys() == data[0].keys() for r in data), "missing evidence " + name)
        files.append(
            output.save(
                out, name, data, compress=name not in {"history", "windows", "giant", "costs", "paired"}
            )
        )
    audit = {
        "score": False,
        "level": 13,
        "registry": sha(SOURCES.read_bytes()),
        "files": files,
        "decisions": [len(events), sha(blob)],
        "patients": [n, sha(patients)],
        "modes": {"station": guard, "giant": mouth},
        "roster": len(classes),
        "rowsPerPlan": len(classes) * len(modes) * 572,
        "distinctHandsByOpeningAndMode": distinct,
        "atStation": arrivals,
        "checksPerPlan": len(modes) * 6 * len(classes),
        "plans": sample.TRAITS,
        "fields": sample.FIELDS,
        "arms": sample.test.PLANS,
        "caps": {**other.cost.BUDGET, "estimate": other.cost.BUDGET["sixth"]},
        "sentinels": other.gate.room.POLICIES,
        "scripts": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("timely_*.py"))},
    }
    (out / "audit.json").write_text(json.dumps(audit, sort_keys=True, indent=2) + "\n", encoding="utf8")
    return audit["rowsPerPlan"], arrivals, len(events), len(files)


if __name__ == "__main__":
    *inputs, health, replica, runs, out = map(Path, sys.argv[1:])
    print(build(inputs, health, replica, runs, out))
