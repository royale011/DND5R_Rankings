"""Build a non-rating evidence set from authenticated public trials."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as table
from . import secure_checks as checks
from . import secure_day as day
from . import secure_extend as after
from . import secure_history as past
from . import secure_hold as hold
from . import secure_summary as stats
from . import secure_trials as base
from . import secure_witness as witness
from .chain_catalog import read, require
from .live_pilot import sha
from .roles_report import verify as verify_prior
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "secure_sources.json"
PRIOR = ROOT / "docs/work-notes/roles-20261219"
RUNS = (
    "legacy",
    "allNext",
    "probe",
    "probeNext",
    "aid",
    "aidNext",
    "more",
    "journeys",
    "travel",
    "balanced",
    "replication",
)


def verify():
    verify_prior()
    registry = json.loads(PINS.read_bytes())
    for path, checksum in registry["files"].items():
        require(sha((ROOT / path).read_bytes()) == checksum, "changed input " + path)
    require(registry["runs"].keys() == set(RUNS), "measurement changed")
    objects = registry["objects"]
    require(len({(f, k) for f, k, h in objects}) == len(objects), "repeated source")
    for file, key, h in objects:
        require(digest(read(file, key)) == h, "revisit " + file + key)
    return registry


def observations(by):
    out = {}
    for (k, m, b), q in by.items():
        for name, v in (("road", "first"), ("end", "final")):
            out[k, name, m, b] = {
                "safe": q[v + "Safe"],
                "death": q[v + "Dead"],
                "open": q[v + "Open"],
                "together": q[v + "All"],
            }
    return out


def build(paths, health, runs, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(), "external location")
    spec = verify()
    cards = base.t.trials.load(paths, base.t.trials.SIGNATURE)
    jobs = dict(base.t.pick(cards, "whole"))
    costs = base.t.profile.catalogue(health, cards)
    modes, pick = base.t.trials.day.fields()

    def load(name):
        rows = json.loads((runs / name / "sums.json").read_bytes())
        require(digest(rows) == spec["runs"][name], "wrong configuration: " + name)
        return rows

    tables = defaultdict(list)
    with (PRIOR / "history.csv").open(encoding="utf-8-sig") as fp:
        tables["history"].extend(csv.DictReader(fp))
    proof = {}
    for ((s, _, _), _, d), change in zip(
        base.parse("check", load("probe"), jobs, modes), load("probeNext"), strict=True
    ):
        proof[s] = d, after.restored(d, s, change)
    extra = load("more")
    n, redone, snapshots, by = stats.census(
        load("legacy"), load("allNext"), extra, proof, jobs, modes, tables
    )
    size = stats.projected(cards, costs, tables)
    checks.focus_table(load("balanced"), snapshots, modes, tables)
    prior = stats.mercy(load("aid"), load("aidNext"), modes, tables)
    started = load("journeys")
    trips_raw = load("travel")
    trips, confirm = checks.rescue(trips_raw, started, modes, tables)
    examples = list(witness.receipts(trips_raw, cards, costs, modes))
    require(
        all(prior[k] == v for k, v in confirm.items()) and len(confirm) == 572 * len(modes) * 2,
        "rescue mismatch",
    )
    controls = [
        ("stay", x)
        for x in ("stationary", "step", "both", "read", "first", "hurt", "last", "keepStay", "known")
    ]
    controls.extend(
        [
            ("step", "both"),
            ("read", "both"),
            ("keepStay", "keep"),
            ("keepStay", "keepBoth"),
            ("both", "quiet"),
            ("both", "familiar"),
            ("both", "once"),
            ("both", "retry"),
            ("both", "first"),
            ("both", "hurt"),
            ("both", "last"),
            ("keepBoth", "keepQuiet"),
            ("first", "quietFirst"),
        ]
    )
    checks.direction(
        tables,
        "pass",
        observations(by),
        stats.REF,
        [("road", "end")],
        ("safe", "death", "open", "together"),
        base.t.trials.FRESH,
    )
    checks.direction(
        tables,
        "retreat",
        trips,
        "Ref",
        controls,
        ("peopleSafe", "peopleDead", "pending", "allOut", "joined"),
        base.t.HOLD,
    )
    results, _ = checks.rescue(load("replication"), None, modes, tables, trial=True)
    checks.direction(
        tables,
        "replication",
        results,
        "Ref",
        [
            ("stay", "medical"),
            ("both", "medical"),
            ("first", "medical"),
            ("medical", "keepMedical"),
            ("medical", "quietMedical"),
            ("stay", "both"),
            ("stay", "first"),
            ("both", "first"),
            ("both", "hurt"),
            ("both", "last"),
        ],
        ("peopleSafe", "peopleDead", "pending", "allOut", "joined"),
        hold.FRESH,
    )
    tables["previous"] = past.compare()
    out.mkdir()
    example = out / "casts.json"
    example.write_text(
        json.dumps(examples, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf8"
    )
    receipts = []
    for name, rows in sorted(tables.items()):
        require(rows and all(r.keys() == rows[0].keys() for r in rows), "inconsistent output " + name)
        receipts.append(
            table.save(
                out,
                name,
                rows,
                compress=name in {"routes", "seats", "batches", "opposite", "turns", "travel"},
            )
        )
    index = {
        "eligible": False,
        "casts": [len(examples), sha(example.read_bytes())],
        "scope": "confirmed safety at the last demonstrated location",
        "level": 13,
        "selection": pick,
        "sources": sha(PINS.read_bytes()),
        "files": receipts,
        "fields": day.FIELDS,
        "stopLabels": day.STOPS,
        "routes": len(jobs),
        "equivalentInputs": size,
        "physicalRuns": n,
        "resumed": redone,
        "whole": len(jobs) * len(modes) * 572,
        "checks": len(jobs) * len(modes) * len(base.series("check")),
        "plans": list(checks.portal.PLANS),
        "normal": day.NORMAL,
        "replication": list(hold.PLANS),
        "scripts": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("secure_*.py"))},
    }
    (out / "audit.json").write_text(json.dumps(index, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return size, n, redone


if __name__ == "__main__":
    *paths, health, runs, out = map(Path, sys.argv[1:])
    print(build(paths, health, runs, out))
