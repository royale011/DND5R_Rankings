"""Recover the matched turn histories. This study cannot write a rating."""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import captive_report
from . import slot_report as parent
from . import turn_checks as cross
from . import turn_road_review as road
from . import turn_tables as tables
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/turns-20261222"
SCHEMA = "first-personal-turn-v1"
DAYS = ("1A", "1B", "2A")
LARGE = {f"{d}-{k}" for d in DAYS for k in ("records", "falls", "paired")} | {
    "1A-starts"
}
SHEETS = (
    LARGE
    | {"1A-overview", "1A-rooms", "1A-forecast", "history"}
    | {d + "-" + k for d in DAYS for k in ("effects", "cases")}
    | {d + "-" + k for d in DAYS[1:] for k in ("total", "delta")}
)
SOURCES = (
    "capture",
    "cave",
    "town",
    "checks",
    "delay",
    "ledger",
    "pair",
    "plan",
    "priority",
    "road_review",
    "tables",
    "report",
)


def dependencies():
    paths = [HERE / f"turn_{name}.py" for name in SOURCES]
    paths += [
        HERE / name
        for name in (
            "turn_delay.js.inc",
            "turn_response.mjs",
            "turn_tape.mjs",
            "branch_tables.py",
            "town_tables.py",
            "chapter_trials.py",
            "captive_report.py",
        )
    ]
    paths.append(parent.PUBLIC / "evidence.json")
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}


def pins():
    docs = [
        ("book/book-xphb.json", "/bookData/0/data/1/entries/17/entries/9"),
        ("variantrules.json", "/variantrule/51"),
        ("variantrules.json", "/variantrule/221"),
        ("conditionsdiseases.json", "/condition/29"),
        ("spells/spells-xphb.json", "/spell/180"),
        *(
            (
                "adventure/adventure-pabtso.json",
                f"/adventureData/0/data/1/entries/7/entries/4/entries/{i}",
            )
            for i in (3, 4, 5, 7, 8, 9)
        ),
    ]
    return {f"{name}#{ptr}": digest(read(name, ptr)) for name, ptr in docs}


def sheet(k):
    require(k in SHEETS, "unknown report")
    return k + (".csv.gz" if k in LARGE else ".csv")


def rows(k, folder=PUBLIC):
    return captive_report.data(folder / sheet(k))


def events(records, falls):
    index = defaultdict(Counter)
    seen = set()
    for e in falls:
        k = e["receipt"], int(e["visit"]), int(e["step"]), e["who"]
        require(k not in seen, "duplicate fall")
        seen.add(k)
        t = index[e["receipt"]]
        t[e["status"]] += 1
        t["falls"] += 1
        t["late"] += int(e["late"])
        if e["status"] == "before":
            require(
                int(e["step"]) < int(e["aidStep"]) < int(e["nextStep"])
                and int(e["nextHP"]) > 0,
                "order does not demonstrate recovery",
            )
        if int(e["late"]):
            require(
                e["status"] == "miss" and int(e["aidStep"]) > int(e["nextStep"]),
                "wrong late recovery",
            )
    for rec in records:
        t = index.pop(rec["receipt"], Counter())
        require(
            all(t[k] == int(rec[k]) for k in (*tables.log.STEPS, "falls", "late")),
            "different injury count",
        )
    require(not index, "unmatched event")


def agree(day, results):
    # The first decision is taken once per eligible trajectory. All other
    # trajectories cancel. Require the same differences over every opening.
    exp = {
        (x["site"], x["part"]): x
        for x in results[day + "-effects"]
        if x["subset"] == "all"
    }
    if day == "1A":
        t = {(x["grid"], x["part"], x["arm"]): x for x in results["1A-overview"]}
        checks = [
            (g + "/" + k, part, t[g, part, road.delay.source(k)], t[g, part, k])
            for (g, part, k) in t
            if k in road.delay.ARMS
        ]
    else:
        t = {
            (x["site"], x["part"], x["role"], x["action"]): x
            for x in results[day + "-total"]
        }
        checks = [
            (s + "/" + k, p, x, t[s, p, k, "wait"])
            for (s, p, k, a), x in t.items()
            if a == "now"
        ]
    for s, p, x, y in checks:
        row = exp.pop((s, p), {})
        if day != "1A":
            require(row.get("n", 0) == x["changed"], "unmatched opportunity")
        require(
            all(
                F(x[k]) - F(y[k]) == row.get("delta_" + k, 0) for k in tables.TERMS[day]
            ),
            "conditional and complete runs disagree",
        )
    require(not exp, "unassigned contrasts")


def rebuild(data):
    out = {}
    out["1A-overview"], out["1A-rooms"], out["1A-starts"] = tables.road(
        data["1A-records"], data["1A-falls"]
    )
    out["1A-forecast"] = tables.outlook(data["1A-records"])
    deltas = []
    for d in DAYS:
        records = data[d + "-records"]
        events(records, data[d + "-falls"])
        out[d + "-effects"], out[d + "-cases"] = tables.reductions(
            d, records, data[d + "-paired"]
        )
        if d != "1A":
            out[d + "-total"], out[d + "-delta"] = tables.cross(d, records)
            deltas.extend(out[d + "-delta"])
        agree(d, out)
    out["history"] = tables.history(deltas)
    return out


def grid(m, prior):
    require(
        m["1B"]["geometry"] == {"primary": "continuous", "quarantined": {}},
        "altered cave",
    )
    plans = m["1A"]["geometry"]
    require(
        plans
        and plans.keys() == m["1A"]["blocks"].keys()
        and m["1A"]["primary"] == captive_report.primary(prior, plans),
        "missing map",
    )
    checks = [m["2A"]["geometry"], *plans.values()]
    for entry in checks:
        require(
            set(entry["quarantined"]) <= {"square"}
            and entry["primary"]
            == ("alternating" if entry["quarantined"] else "square"),
            "uncleared grid",
        )
    return (
        "alternating"
        if any(
            x["primary"] == "alternating" for x in (prior, m["1A"], m["2A"]["geometry"])
        )
        else "square"
    )


def verified(folder=PUBLIC):
    prior = parent.verified()
    m = json.loads((folder / "evidence.json").read_bytes())
    require(
        m["schema"] == SCHEMA
        and m["scoresWritten"] is m["rankEligible"] is False
        and m["files"] == dependencies()
        and m["rules"] == pins()
        and m["primary"] == grid(m, prior),
        "changed evidence",
    )
    require(
        m["1B"]["parent"] == prior["1B"]["stamp"]
        and m["2A"]["parent"] == prior["higher"]["raw"],
        "unmatched input",
    )
    names = {sheet(k): k for k in SHEETS}
    require(
        len(m["tables"]) == len(names) and {k[0] for k in m["tables"]} == names.keys(),
        "missing sheet",
    )
    counts = {}
    for path, n, h in m["tables"]:
        k = names[path]
        require(
            sha((folder / path).read_bytes()) == h and len(rows(k, folder)) == n > 0,
            "stale " + k,
        )
        counts[k] = n
    require(
        counts["1A-records"] == sum(v[0] for v in m["1A"]["blocks"].values())
        and counts["1A-starts"] == 540 * len(road.ROUTES),
        "invalid population",
    )
    for k in DAYS:
        require(counts[k + "-cases"] == counts[k + "-paired"], "missing delay")
        if k != "1A":
            require(
                counts[k + "-records"]
                == counts[k + "-paired"] + (2560 if k == "1B" else 384),
                "lost run",
            )
    return m


def emit(scout, previous, work, out):
    for path in (scout, previous, work, out):
        require(
            not path.resolve().is_relative_to(ROOT.resolve()),
            "isolated working folder required",
        )
    prior = parent.verified()
    m = {
        "schema": SCHEMA,
        "files": dependencies(),
        "rules": pins(),
        "rankEligible": False,
        "scoresWritten": False,
    }
    data = {}
    for k in DAYS:
        data[k + "-records"], data[k + "-falls"], data[k + "-paired"], m[k] = (
            road.ledger(scout, previous, work)
            if k == "1A"
            else cross.collect(previous, work, k)
        )
        print(
            "inspected",
            k,
            len(data[k + "-records"]),
            len(data[k + "-paired"]),
            flush=True,
        )
    m["primary"] = grid(m, prior)
    data.update(rebuild(data))
    require(data.keys() == SHEETS, "incomplete")
    out.mkdir(exist_ok=True, parents=True)
    m["tables"] = [
        save(out, k, v, compress=k in LARGE) for k, v in sorted(data.items())
    ]
    (out / "evidence.json").write_text(json.dumps(m, indent=2, sort_keys=True) + "\n")
    verified(out)
    print("checked", len(SHEETS), m["primary"], flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verified()
    else:
        emit(*map(Path, sys.argv[1:]))
