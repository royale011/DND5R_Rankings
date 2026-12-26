"""Verify both rulers and both rosters. The observation cannot write a ranking."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, grid_policy, junction_revisit
from . import den_reentry_aid as recovery
from . import den_reentry_choice as choice
from . import den_reentry_runs as runs
from . import den_reentry_short as short
from . import den_reentry_tables as tables
from . import mouth_report as parent
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/den-reentry-20261223"
SCHEMA = "h6-fork-v1"
HERE = Path(__file__).parent
BULK = {
    "decision",
    "cases",
    "records",
    "timeline",
    "smallerRoutes",
    "smallerCases",
    "smallTimeline",
    "care",
    "pairs",
    "totals",
}
ALL = BULK | {"history", "matched", "changes", "versus", "smaller", "frontier"}
COUNTS = {
    "cases": 556,
    "records": 4706,
    "smallerCases": 18,
    "smallerRoutes": 720,
    "care": 16,
    "decision": 64,
    "matched": 64,
    "smaller": 10,
    "frontier": 120,
    "versus": 216,
}


def pins():
    f = "adventure/adventure-pabtso.json"
    p = "/adventureData/0/data/1/entries/7/entries/"
    sources = [
        (f, p + "3/entries/4"),
        *((f, p + "4/entries/" + str(i)) for i in range(3, 10)),
        ("class/class-rogue.json", "/classFeature/27"),
        ("actions.json", "/action/27"),
        ("items.json", "/item/1672"),
        *(("variantrules.json", "/variantrule/" + str(i)) for i in (29, 136, 147, 162)),
        *(
            ("bestiary/bestiary-mm.json", "/monster/" + str(i))
            for i in (68, 196, 197, 425)
        ),
        *(
            ("spells/spells-xphb.json", "/spell/" + str(i))
            for i in (180, 209, 220, 304)
        ),
    ]
    return {k + "#" + z: digest(read(k, z)) for k, z in sources}


def files():
    members = sorted(
        file
        for file in HERE.glob("den_reentry_*")
        if file.suffix in {".py", ".mjs", ".inc"}
    )
    members.extend(
        [
            HERE / name
            for name in (
                "junction_revisit.py",
                "responder_chamber.py",
                "return_verify.py",
                "grid_policy.py",
                "margin_review.py",
            )
        ]
    )
    members.extend(
        [parent.PUBLIC / "evidence.json", junction_revisit.PUBLIC / "evidence.json"]
    )
    return {str(file.relative_to(ROOT)): sha(file.read_bytes()) for file in members}


def ruler(previous, phases):
    require(
        phases.keys() == {"main", "three", "rescue", "threeRescue", "decision"},
        "missing replay",
    )
    primary = previous
    for k in phases.values():
        q = k["quarantined"]
        if set(q) - {"square"}:
            raise grid_policy.RangeConflict("comparison unavailable")
        require(
            k["primary"] == ("alternating" if q else "square"), "unexplained switch"
        )
        if q:
            primary = "alternating"
    return primary


def filename(k):
    require(k in ALL, "unknown table")
    return k + (".csv.gz" if k in BULK else ".csv")


def rows(name, folder=PUBLIC):
    return captive_report.data(folder / filename(name))


def verified(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    prev = parent.verified()
    junction_revisit.verified()
    require(
        h["schema"] == SCHEMA
        and h["files"] == files()
        and h["rules"] == pins()
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["primary"] == ruler(prev["primary"], h["proof"]),
        "different authority",
    )
    names = {filename(k): k for k in ALL}
    require(
        set(names) == {r[0] for r in h["tables"]} and len(h["tables"]) == len(ALL),
        "missing data",
    )
    for name, n, stamp in h["tables"]:
        k = names[name]
        require(
            sha((folder / name).read_bytes()) == stamp
            and len(rows(k, folder)) == n == COUNTS.get(k, n) > 0,
            "stale " + k,
        )
    for m, k in (("main", "cases"), ("three", "smallerCases")):
        actual = rows(k, folder)
        require(
            h["versions"][m] == Counter(c["program"] for c in actual),
            "changed sealed program",
        )
    require(
        h["plans"] == {m: runs.roster(m) for m in runs.parent.CORE}
        and h["short"] == short.plans(),
        "different decision sets",
    )
    return h


def emit(seed, work, target):
    require(
        not any(
            p.resolve().is_relative_to(ROOT.resolve()) for p in (seed, work, target)
        ),
        "external only",
    )
    prev = parent.verified()
    main, three = (
        recovery.finish(seed, work, work / "rescue", key, load(work / key, "checked"))
        for key in ("official", "short")
    )
    data = {k: main[k] for k in ("records", "cases", "timeline")}
    data.update(
        smallerRoutes=three["records"],
        smallerCases=three["cases"],
        smallTimeline=three["timeline"],
        care=main["care"] + three["care"],
    )
    data["decision"], clock = choice.independent(seed, work, three)
    data.update(tables.outputs(main["records"], three["records"]))
    require(set(data) == ALL, "unknown set of sheets")
    checks = {
        "main": main["geometry"],
        "three": three["geometry"],
        "rescue": main["careGrid"],
        "threeRescue": three["careGrid"],
        "decision": clock,
    }
    target.mkdir(parents=True)
    meta = {
        "schema": SCHEMA,
        "rankEligible": False,
        "scoresWritten": False,
        "rules": pins(),
        "files": files(),
        "proof": checks,
        "primary": ruler(prev["primary"], checks),
        "versions": {
            "main": Counter(c["program"] for c in main["cases"]),
            "three": Counter(c["program"] for c in three["cases"]),
        },
        "plans": {m: runs.roster(m) for m in runs.parent.CORE},
        "short": short.plans(),
        "tables": [
            save(target, k, s, compress=k in BULK) for k, s in sorted(data.items())
        ],
    }
    (target / "evidence.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    verified(target)
    print(meta["primary"], {k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
