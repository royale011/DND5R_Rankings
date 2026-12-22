"""Diagnostic only. Rebuild the matched intervention tables without touching ratings."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import captive_report, fungi_edition, giants_sources
from . import slot_edition as ed
from . import slot_evidence as proofs
from . import slot_pulse as pulse
from . import slot_road_review as road
from . import slot_street_review as street
from . import slot_tables as tables
from . import slot_trials as runs
from . import slot_witness as burst
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/slots-20261222"
SCHEMA = "spend-on-danger-v1"
DAYS = ("1B", "2A")
LARGE = {k + "-" + g for k in ("1A", *DAYS) for g in ("records", "paired")} | {
    "pulse",
    "witness",
}
SHEETS = {
    "1A-windows",
    "1A-summary",
    "1A-changes",
    "1A-paired",
    "1A-records",
    "2A-upper",
    "2A-options",
    "2A-dig",
    "pulse",
    "witness",
    "seconds",
    "news",
    "history",
} | {
    card + "-" + k
    for card in DAYS
    for k in ("records", "summaries", "changes", "paired")
}


def pins():
    checks = [
        ("conditionsdiseases.json", "/status/0"),
        ("bestiary/bestiary-mm.json", "/monster/174"),
        (
            "adventure/adventure-pabtso.json",
            "/adventureData/0/data/1/entries/7/entries/4/entries/5",
        ),
    ]
    for code in (304, 220, 283, 143, 191, 380):
        checks.append(("spells/spells-xphb.json", f"/spell/{code}"))
    for obj, names in [
        (
            giants_sources.RECORDS,
            ("attack", "fragment", "Fire Giant", "Magmin", "Orc", "Orog", "Aid"),
        ),
        (
            fungi_edition.RECORDS,
            ("B6", "level2", "crystal", "Fire Snake", "Fume Drake", "ending"),
        ),
    ]:
        for n in names:
            if n == "Aid":
                checks.append(("spells/spells-xphb.json", "/spell/1"))
                continue
            path, ptr, fingerprint = obj[n]
            require(
                digest(read(path, ptr)) == fingerprint, "changed scenario rule " + n
            )
            checks.append((path, ptr))
    return {a + "#" + b: digest(read(a, b)) for a, b in checks}


def dependencies():
    names = (
        "draw_scopes.mjs",
        "draw_report.py",
        "frontier_town.py",
        "frontier_town_report.py",
        "aftermath_scores.py",
        "aftermath_evidence.py",
        "aftermath_audit.py",
        "controlled_rules.py",
        "fungi_focus.py",
        "fungi_choices.py",
        "fungi_parent.py",
        "seagrow_blackout.mjs",
        "grid_policy.py",
        "current_contracts.mjs",
        "card_contracts.mjs",
        "margin_review.py",
        "scout_report.py",
        "scout_runs.py",
        "scout_review.py",
        "scout_verify.py",
        "scout_timing.py",
    )
    paths = [HERE / f for f in names] + [road.engine.previous.PUBLIC / "evidence.json"]
    paths += sorted(
        p for p in HERE.glob("slot_*") if p.suffix in (".py", ".mjs", ".inc")
    )
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}


def rows(name, folder=PUBLIC):
    require(name in SHEETS, "unknown sheet")
    return captive_report.data(
        folder / (name + (".csv.gz" if name in LARGE else ".csv"))
    )


def events(shots, info):
    groups = defaultdict(Counter)
    lessons = defaultdict(Counter)
    for p in shots:
        for part in (p["block"], "all"):
            for species in (p["kind"], "all"):
                v = groups[part, p["plan"], species]
                v["n"] += 1
                for k in pulse.MEASURE:
                    for magic in ("ray", "missile"):
                        v[magic + "_" + k] += int(p[magic + "_" + k])
    for p in info:
        for panel in (p["block"], "all"):
            d = lessons[panel]
            d["candidates"] += 1
            for k in (
                "changed",
                "warning",
                "oldGift",
                "newGift",
                "oldDeath",
                "newDeath",
                "oldFalls",
                "newFalls",
            ):
                d[k] += int(p[k])
    return [
        dict(part=p, plan=a, kind=k, **v) for (p, a, k), v in sorted(groups.items())
    ], [dict(part=p, **v) for p, v in sorted(lessons.items())]


def rebuild(data):
    result = {}
    for day in DAYS:
        sums, changes, diff = tables.summarize(day, data[day + "-records"])
        result[day + "-summaries"] = sums
        result[day + "-changes"] = changes
        result[day + "-paired"] = diff
    result["history"] = tables.history(result["1B-changes"], result["2A-changes"])
    result["1A-summary"], result["1A-changes"], result["1A-paired"] = road.reduce(
        data["1A-records"]
    )
    result["1A-windows"] = road.windows(data["1A-records"])
    result["seconds"], result["news"] = events(data["pulse"], data["witness"])
    result["2A-options"] = street.totals(data["2A-upper"])
    return result


def verified(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_text())
    require(
        meta["schema"] == SCHEMA
        and meta["scoresWritten"] is meta["rankEligible"] is False
        and meta["files"] == dependencies()
        and meta["rules"] == pins(),
        "stale resource study",
    )
    require(
        meta["1B"]["geometry"] == {"primary": "continuous", "quarantined": {}}
        and meta["retired"]["included"] is False,
        "wrong map",
    )
    decisions = [
        meta["2A"]["geometry"],
        meta["higher"]["geometry"],
        *meta["1A"]["geometry"].values(),
    ]
    require(
        all(
            t["primary"] == ("alternating" if t["quarantined"] else "square")
            and "alternating" not in t["quarantined"]
            for t in decisions
        )
        and meta["primary"]
        == (
            "alternating"
            if meta["1A"]["primary"] == "alternating"
            or any(t["quarantined"] for t in decisions)
            else "square"
        ),
        "mixed grids",
    )
    counts = {
        day + "-records": len(list(runs.queries(day))) * len(runs.policies(day))
        for day in DAYS
    }
    counts.update(
        {
            "1A-records": sum(t[0] for t in meta["1A"]["blocks"].values()),
            "2A-dig": 192,
            "2A-upper": 576,
            "1A-summary": 42,
        }
    )
    require(
        all(meta[day]["openings"] == len(list(runs.queries(day))) for day in DAYS),
        "partial roster",
    )
    files = {k + (".csv.gz" if k in LARGE else ".csv"): k for k in SHEETS}
    require(
        len(meta["tables"]) == len(files)
        and {f[0] for f in meta["tables"]} == files.keys(),
        "missing ledger",
    )
    for file, n, h in meta["tables"]:
        k = files[file]
        require(
            sha((folder / file).read_bytes()) == h
            and len(rows(k, folder)) == n == counts.get(k, n) > 0,
            "changed " + file,
        )
    return meta


def emit(old, root, out):
    for p in (old, root, out):
        require(not p.resolve().is_relative_to(ROOT.resolve()), "isolated workspace")
    m = {
        "schema": SCHEMA,
        "files": dependencies(),
        "rules": pins(),
        "scoresWritten": False,
        "rankEligible": False,
    }
    data = {}
    for day in DAYS:
        base = root if day == "1B" else root / "repaired"
        versions = ed.build(base, day)
        data[day + "-records"], m[day] = proofs.collect(base, day, versions)
        m[day]["versions"] = versions
        print("verified", day, m[day]["executed"], flush=True)
    m["retired"] = {
        "included": False,
        "versions": ed.build(root, "2A", historical=True),
    }
    data["2A-dig"], data["2A-upper"], m["higher"] = street.compare(root)
    data["1A-records"], m["1A"] = road.collect(old, root)
    m["primary"] = (
        "alternating"
        if any(
            z["primary"] == "alternating"
            for z in (m["1A"], m["2A"]["geometry"], m["higher"]["geometry"])
        )
        else "square"
    )
    data["pulse"] = list(pulse.check(root))
    data["witness"] = list(burst.check(root))
    data.update(rebuild(data))
    require(data.keys() == SHEETS, "wrong set of observations")
    out.mkdir(parents=True, exist_ok=True)
    m["tables"] = [
        save(out, k, items, compress=k in LARGE) for k, items in sorted(data.items())
    ]
    (out / "evidence.json").write_text(json.dumps(m, indent=2, sort_keys=True) + "\n")
    verified(out)
    print({k: len(v) for k, v in data.items()}, flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*[Path(x) for x in sys.argv[1:]])
