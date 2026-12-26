"""Reconcile H8 calls, movement, travel and the conditional pursuit clocks."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, grid_policy
from . import mouth_chase as chase
from . import mouth_tables as tables
from . import niche_report as parent
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/mouth-20261223"
SCHEMA = "chimney-response-v1"
LARGE = {"messages", "records", "positions", "paired", "contacts"}
SHEETS = LARGE | {"cases", "decisions", "totals", "changes", "history", "pursuit"}
SIZES = {
    "cases": 333,
    "messages": 333 * 12,
    "records": 333 * 13,
    "decisions": 122,
    "totals": 6 * 2 * 2 * 3 * 2 * 13,
    "changes": 6 * 2 * 2 * 3 * 13,
    "paired": (512 * 2 + 128 * 4) * 2 * 2 * 13,
}
GROUPS = {
    "sample": 59,
    "repeat": 192,
    "roles": 40,
    "wolf-roles": 22,
    "wolf-sample": 16,
    "extra": 4,
}


def pins():
    doc = "adventure/adventure-pabtso.json"
    p = "/adventureData/0/data/1/entries/7/entries/4/entries/"
    chapter = "/bookData/0/data/1/entries/16/entries/"
    sources = [
        (doc, p + "4/entries/5"),
        (doc, "/adventureData/0/data/1/entries/7/entries/3/entries/4"),
        (doc, p + "9/entries/7"),
        ("book/book-xphb.json", chapter + "2/entries/3/entries/2"),
        ("book/book-xphb.json", chapter + "3/entries/9"),
        (
            "book/book-xdmg.json",
            "/bookData/0/data/1/entries/8/entries/5/entries/4/entries/1",
        ),
        *(("actions.json", f"/action/{i}") for i in (6, 9, 11, 31)),
        *(("variantrules.json", f"/variantrule/{i}") for i in (29, 53, 162)),
        *(("bestiary/bestiary-mm.json", f"/monster/{i}") for i in (68, 196, 425)),
    ]
    return {f + "#" + k: digest(read(f, k)) for f, k in sources}


def files():
    code = sorted(
        p for p in HERE.glob("mouth_*") if p.suffix in {".mjs", ".inc", ".py"}
    )
    code.extend(
        [
            parent.PUBLIC / "evidence.json",
            HERE / "grid_policy.py",
            HERE / "replay_csv.py",
            HERE / "turn_tables.py",
            HERE / "branch_evidence.py",
            HERE / "cordon_grants.py",
        ]
    )
    return {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in code}


def primary(previous, checks):
    require(
        checks.keys() == {"movement", "pressure"} and previous in grid_policy.MODES,
        "incomplete measurements",
    )
    standard = previous
    for state in checks.values():
        faults = state["quarantined"]
        if set(faults) - {"square"}:
            raise grid_policy.RangeConflict("compare both rulers again")
        require(
            state["primary"] == ("alternating" if faults else "square"),
            "unjustified fallback",
        )
        if faults:
            standard = "alternating"
    return standard


def filename(k):
    require(k in SHEETS, "unknown response table")
    return k + (".csv.gz" if k in LARGE else ".csv")


def rows(k, folder=PUBLIC):
    return captive_report.data(folder / filename(k))


def verified(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    prior = parent.verified()
    require(
        h["schema"] == SCHEMA
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["rules"] == pins()
        and h["files"] == files()
        and h["primary"] == primary(prior["primary"], h["proof"]),
        "different edition",
    )
    expect = {filename(k): k for k in SHEETS}
    require(
        len(h["tables"]) == len(SHEETS)
        and {x[0] for x in h["tables"]} == expect.keys(),
        "missing table",
    )
    for f, n, hash_ in h["tables"]:
        key = expect[f]
        require(
            sha((folder / f).read_bytes()) == hash_
            and n == len(rows(key, folder)) == SIZES.get(key, n) > 0,
            "stale " + f,
        )
    cases = rows("cases", folder)
    require(
        Counter(x["group"] for x in cases) == GROUPS
        and h["versions"] == Counter(x["version"] for x in cases),
        "unmatched programs",
    )
    return h


def rebuild(records, points, positions):
    require(len(positions) == sum(int(t["returner"]) for t in records), "missing posts")
    data = tables.outputs(records, points)
    data["pursuit"] = chase.summarize(positions, records)
    return data


def emit(home, post, out):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (home, post, out)),
        "external only",
    )
    old = parent.verified()
    raw = load(home, "verified")
    places, check = chase.collect(home, post)
    data = {k: raw[k] for k in ("messages", "records", "cases", "decisions")}
    data["positions"] = places
    data.update(rebuild(raw["records"], raw["decisions"], places))
    require(data.keys() == SHEETS, "wrong response tables")
    checks = {"movement": raw["ruler"], "pressure": check}
    out.mkdir(parents=True)
    h = {
        "schema": SCHEMA,
        "files": files(),
        "rules": pins(),
        "rankEligible": False,
        "scoresWritten": False,
        "primary": primary(old["primary"], checks),
        "proof": checks,
        "versions": raw["versions"],
        "tables": [
            save(out, k, v, compress=k in LARGE) for k, v in sorted(data.items())
        ],
    }
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verified(out)
    print(h["primary"], {k: len(v) for k, v in data.items()})


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
