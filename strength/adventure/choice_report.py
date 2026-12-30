"""Validate the matched path study and generate the public, non-rating evidence."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from ..storage import ROOT
from . import chapter_trials as table
from . import choice_calibration as extra
from . import choice_chapters as mission
from . import choice_days as days
from . import choice_extra as followup
from . import choice_probe as new
from . import choice_review as review
from . import timely_report
from .chain_catalog import read, require
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "choice_sources.json"
PRIOR = ROOT / "docs/work-notes/timely-20261219"
RUNS = (
    "testpost",
    "post",
    "postnew",
    "routeCheck",
    "routeA",
    "routeB",
    "budget",
    "continue",
    "cross",
    "verify",
    "dart",
)
SMALL = {"weights", "history", "grouping", "alternative", "robust"}
LEVELS = {
    "days": tuple(range(1, 21)),
    "books": tuple(range(1, 21)),
    "held": tuple(range(1, 21)),
    "extra": followup.LEVELS,
}


def verify():
    timely_report.verify()
    pins = json.loads(PINS.read_bytes())
    require(set(pins["runs"]) == set(RUNS) and set(pins["levels"]) == set(LEVELS), "incomplete archive")
    for f, h in pins["files"].items():
        require(sha((ROOT / f).read_bytes()) == h, "different dependency " + f)
    require(len(pins["objects"]) == len({(f, k) for f, k, h in pins["objects"]}), "duplicate object")
    for f, k, h in pins["objects"]:
        require(digest(read(f, k)) == h, "review " + f + k)
    return pins


def validate(folder, pins):
    for name, levels in LEVELS.items():
        require(set(pins["levels"][name]) == set(map(str, levels)), "missing level")
        for j in levels:
            file = folder / name / f"{j}.json"
            require(sha(file.read_bytes()) == pins["levels"][name][str(j)], "changed data " + str(file))
    for key in ("verify", "dart"):
        raw = json.loads((folder / (key + ".json")).read_bytes())
        require(digest(raw) == pins["trials"][key], "unverified spell")
    engine = folder / "source" / "engines" / days.ENGINE
    require(sha((engine / "choices.mjs").read_bytes()) == pins["runtime"], "unrecognized instrumentation")


def representative(dataset, second, modes, tables):
    # Do not count replays with changed experimental preparations a second time.
    shadow = defaultdict(list)
    extra.validate_sample(second, modes, dataset, shadow)
    for r in shadow["challenge"]:
        if r["path"].endswith("/test"):
            tables["missile"].append(r)


def choices(folder, out):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new cache path")
    pins = verify()
    validate(folder, pins)

    def load(name):
        data = json.loads((folder / name / "sums.json").read_bytes())
        require(digest(data) == pins["runs"][name], "different replays " + name)
        return data

    tables = defaultdict(list)
    with (PRIOR / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"].extend(csv.DictReader(f))
    books = folder / "books"
    plans = review.schedules(books, tables)
    a, first = review.legacy(folder / "days", books, plans, tables, False)
    b, held = review.legacy(folder / "held", books, plans, tables, True)
    review.reversals(plans, a, b, tables)
    more = extra.expanded(folder / "extra", plans, tables)
    schedule = mission.crew.cases("all") + mission.crew.cases("fresh")
    fields, station = mission.crew.trial.base.trials.day.fields()
    modes, giant = mission.giant.verify_geometry()
    mission.count(
        "station", load("post") + load("postnew"), schedule, fields, plans, tables, check=load("testpost")
    )
    controls = {}
    mission.count(
        "giant",
        load("routeA") + load("routeB"),
        schedule,
        modes,
        plans,
        tables,
        check=load("routeCheck"),
        prior=controls,
    )
    reserve = load("budget")
    mission.count("reserve", reserve, schedule, modes, plans, tables, prior=controls)
    augmented = mission.extend(reserve, load("cross"), load("continue"), tables)
    mission.count("resume", augmented, schedule, modes, plans, tables)
    original = load("verify")
    second = load("dart")
    for (s, x), (t, y) in zip(original, second, strict=True):
        require(
            s == t
            and [v for v in x if not v[0].endswith("/test")] == [v for v in y if not v[0].endswith("/test")],
            "changed normal party in alternate probe",
        )
    extra.validate_sample(original, modes, plans, tables)
    representative(plans, second, modes, tables)
    tests = [r for r in tables["history"] if r["scope"].startswith("secure-balance-")]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in tests) == len(tables["opposite"]),
        "direction counts",
    )
    headers = set()
    for r in tables["estimates"]:
        k = tuple(r[f] for f in ("sample", "scope", "group", "mode", "plan", "batch", "metric", "class"))
        require(k not in headers and r["low"] <= r["point"] <= r["high"], "ambiguous point")
        headers.add(k)
    out.mkdir()
    signed = []
    for k, v in sorted(tables.items()):
        require(v and all(r.keys() == v[0].keys() for r in v), "unpaired table " + k)
        signed.append(table.save(out, k, v, compress=k not in SMALL))
    summary = {
        "eligible": False,
        "changesWeights": False,
        "schema": 1,
        "sources": sha(PINS.read_bytes()),
        "files": signed,
        "names": review.names,
        "cases": len(schedule),
        "additional": len(new.cases()),
        "firstPerJob": days.N,
        "confirmPerJob": days.FRESH,
        "largerPerJob": followup.SAMPLES,
        "measuredLevels": [first, held, more],
        "maps": {"station": station, "giant": giant},
        "identityComparisons": sum(r["n"] for r in tests),
        "opposite": len(tables["opposite"]),
        "replicated": sum(r["both"] for r in tables["opposite"]),
        "code": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("choice_*.py"))},
    }
    (out / "audit.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return len(signed), len(headers), len(tables["opposite"])


if __name__ == "__main__":
    print(choices(Path(sys.argv[1]), Path(sys.argv[2])))
