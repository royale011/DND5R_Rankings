"""Public checks for independently reproducible 1A and 2A diagnostics."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, den_reentry_report, grid_policy, turn_report
from . import care_request_stop as recovery
from . import care_request_tables as tab
from . import triboar_results as area
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/care-request-20261223"
SCHEMA = "aid-and-triboar-v1"
BULK = {
    "firstCases",
    "visits",
    "firstLog",
    "lateCases",
    "revisit",
    "lateLog",
    "falls",
    "streetCases",
    "spellLog",
}
NAMES = BULK | {
    "totals",
    "triggered",
    "delta",
    "history",
    "later",
    "climb",
    "streets",
    "comparisons",
}
COUNTS = {
    "firstCases": 868,
    "visits": 6076,
    "firstLog": 5208,
    "lateCases": 288,
    "revisit": 992,
    "lateLog": 768,
    "falls": 1460,
    "streetCases": 1152,
    "spellLog": 1152,
    "streets": 72,
    "comparisons": 192,
    "totals": 168,
    "triggered": 168,
    "delta": 96,
    "climb": 48,
    "later": 26,
}


def files():
    names = [
        p
        for prefix in ("care_request", "triboar_")
        for p in sorted(HERE.glob(prefix + "*"))
        if p.suffix in {".py", ".mjs", ".inc"}
    ]
    names.extend(
        [
            den_reentry_report.PUBLIC / "evidence.json",
            turn_report.PUBLIC / "evidence.json",
        ]
    )
    names.extend(
        HERE / k
        for k in (
            "grid_policy.py",
            "cordon_grants.py",
            "turn_town.py",
            "slot_evidence.py",
            "responder_chamber.py",
            "margin_review.py",
        )
    )
    return {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in names}


def sources():
    rules = [
        (
            "adventure/adventure-pabtso.json",
            "/adventureData/0/data/1/entries/7/entries/4/entries/7",
        ),
        (
            "adventure/adventure-pabtso.json",
            "/adventureData/0/data/1/entries/7/entries/4/entries/4/entries/5",
        ),
        ("adventure/adventure-skt.json", "/adventureData/0/data/2/entries/5/entries/5"),
        ("book/book-xdmg.json", "/bookData/0/data/1/entries/9/entries/5/entries/4"),
        (
            "book/book-xphb.json",
            "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/3",
        ),
        ("actions.json", "/action/27"),
        ("items.json", "/item/1672"),
        ("items.json", "/item/1015"),
        ("conditionsdiseases.json", "/status/2"),
        *(("conditionsdiseases.json", f"/condition/{i}") for i in (3, 13)),
        *(("spells/spells-xphb.json", f"/spell/{i}") for i in (143, 191, 180, 380)),
        *(
            ("variantrules.json", f"/variantrule/{i}")
            for i in (11, 18, 32, 39, 129, 135, 211, 221)
        ),
        *(
            ("bestiary/bestiary-mm.json", f"/monster/{i}")
            for i in (37, 140, 197, 261, 297, 300)
        ),
    ]
    return {name + "#" + index: digest(read(name, index)) for name, index in rules}


def decide(previous, phases):
    require(
        set(phases) == {"first", "return", "movement", "area", "focus", "focusArea"}
        and len(previous) == 2
        and all(g in grid_policy.MODES for g in previous),
        "incomplete rulers",
    )
    fallback = "alternating" in previous
    for data in phases.values():
        if set(data["quarantined"]) - {"square"}:
            raise grid_policy.RangeConflict("comparison not usable")
        bad = bool(data["quarantined"])
        require(
            data["primary"] == ("alternating" if bad else "square"),
            "unjustified switch",
        )
        fallback |= bad
    return "alternating" if fallback else "square"


def file(k):
    require(k in NAMES, "unknown table")
    return k + (".csv.gz" if k in BULK else ".csv")


def rows(k, root=PUBLIC):
    return captive_report.data(root / file(k))


def rebuild(first, repeat, stops, streets):
    totals = tab.initial(first)
    more, history = area.summarize(streets)
    totals.update(more)
    totals["history"].extend(history)
    totals["climb"] = tab.drops(first, stops)
    totals["later"] = tab.later(repeat)
    return totals


def verified(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    prior = [p.verified()["primary"] for p in (den_reentry_report, turn_report)]
    require(
        h["schema"] == SCHEMA
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["files"] == files()
        and h["rules"] == sources()
        and h["primary"] == decide(prior, h["rulers"]),
        "unmatched diagnostics",
    )
    index = {file(k): k for k in NAMES}
    require(
        len(h["tables"]) == len(index) and {t[0] for t in h["tables"]} == index.keys(),
        "incomplete tables",
    )
    for f, n, stamp in h["tables"]:
        k = index[f]
        require(
            sha((folder / f).read_bytes()) == stamp
            and len(rows(k, folder)) == n == COUNTS.get(k, n) > 0,
            "stale " + f,
        )
    for k in ("firstCases", "lateCases", "streetCases"):
        require(
            Counter(t["program"] for t in rows(k, folder)) == h["bundles"][k],
            "changed executable",
        )
    return h


def emit(work, folder):
    require(
        all(not d.resolve().is_relative_to(ROOT.resolve()) for d in (work, folder)),
        "external only",
    )
    original, again, town, focus = [
        load(work / name, "checked") for name in ("main", "return", "streets", "focus")
    ]
    falls = recovery.reconcile(work / "main", work / "cross")
    data = {
        "firstCases": original["cases"],
        "lateCases": again["cases"],
        "firstLog": original["logs"],
        "lateLog": again["logs"],
        "visits": original["records"],
        "revisit": again["records"],
        "falls": falls,
        "streetCases": town["cases"] + focus["cases"],
        "spellLog": town["spells"] + focus["spells"],
    }
    data.update(rebuild(data["visits"], data["revisit"], falls, data["streetCases"]))
    require(data.keys() == NAMES, "different sheets")
    phases = {
        "first": original["grid"],
        "return": again["grid"],
        "movement": town["geometry"],
        "area": town["areas"],
        "focus": focus["geometry"],
        "focusArea": focus["areas"],
    }
    prior = [p.verified()["primary"] for p in (den_reentry_report, turn_report)]
    folder.mkdir(parents=True)
    header = {
        "schema": SCHEMA,
        "rankEligible": False,
        "scoresWritten": False,
        "rulers": phases,
        "primary": decide(prior, phases),
        "rules": sources(),
        "files": files(),
        "bundles": {
            k: Counter(t["program"] for t in data[k])
            for k in ("firstCases", "lateCases", "streetCases")
        },
        "tables": [
            save(folder, k, values, compress=k in BULK)
            for k, values in sorted(data.items())
        ],
    }
    (folder / "evidence.json").write_text(
        json.dumps(header, sort_keys=True, indent=2) + "\n"
    )
    verified(folder)
    print(
        header["primary"], len(header["tables"]), {k: len(v) for k, v in data.items()}
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
