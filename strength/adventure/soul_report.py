"""Proof of transport and the ritual at four actual calls. No rank writes."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import soul_checks as audit
from . import soul_compare as compare
from . import soul_convoy as convoy
from . import soul_ferry as ferry
from . import soul_finish as end
from . import soul_journey as journey
from . import soul_outcomes as outcomes
from . import soul_seats as seat
from . import soul_shifts as trends
from . import soul_site as site
from . import soul_snapshot as snap
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/soul-20261224"
HERE = Path(__file__).parent
TAPE = "sessions.jsonl.xz"
FILES = (
    "shifts.py",
    "snapshot.py",
    "seats.py",
    "journey.py",
    "journey.js.inc",
    "pilot.js.inc",
    "ferry.py",
    "ferry.js.inc",
    "step.js.inc",
    "site.py",
    "ritual.py",
    "convoy.py",
    "checks.py",
    "compare.py",
    "finish.py",
    "operation.js.inc",
    "end.js.inc",
    "outcomes.py",
    "report.py",
)
NAMES = (
    "receipts",
    "station",
    "return",
    "transport",
    "transport-net",
    "thresholds",
    "ritual",
    "ritual-pairs",
    "ritual-net",
    "continuations",
    "weighted",
    "history",
    "shifts",
)
PROGRAMS = {
    "soul": (snap.CODE, snap.driver),
    "route": (site.PARENT, journey.driver),
    "at-table": (end.PARENT, site.driver),
    "ferry": (
        "13e8e2a56b77a100c6ae7edf81cf0191df137138e09b49e8ad36b8b39483477e",
        ferry.driver,
    ),
    "finish": (
        "2871ea54b7247db674d64903a3f6ff1108a1e3e461f566b8cf12ab9380a15e48",
        end.driver,
    ),
}
PROGRAMS["support"] = PROGRAMS["finish"]


def references():
    return {
        "schema": "soul-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "history": sha(trends.HISTORY.read_bytes()),
        "prior": sha((snap.previous.PUBLIC / "evidence.json").read_bytes()),
        "inputs": seat.references(),
        "programs": {k: [h, digest(make())] for k, (h, make) in PROGRAMS.items()},
        "kits": {
            f"{l}/{c}": digest(seat.kit(c, l))
            for c in ("Wizard", "Warlock", "Cleric", "Rogue", "Ref")
            for l in (9, 10)
        },
        "local": {k: sha((HERE / ("soul_" + k)).read_bytes()) for k in FILES},
    }


def calculate(load):
    pins = references()
    calls = snap.calls()
    seen = set()
    counts = Counter()

    def get(label, q):
        stamp = digest(q)
        require((label, stamp) not in seen, "duplicate branch")
        v = load(label, stamp, q)
        require(
            v["q"] == q
            and not v["rankEligible"]
            and [v["code"], v["driver"]] == pins["programs"][label],
            "mismatched replay",
        )
        counts[label] += 1
        seen.add((label, stamp))
        key = (q["level"], q["seed"])
        if label not in ("finish", "support"):
            audit.anchor(calls[key][1], v)
        return key, v

    docs = {}
    teams = {}
    visits = {}
    entries = []
    rituals = []
    journeys = []
    workings = []
    physical_costs = []
    physical = []
    cases = {}
    landings = []
    amounts = []
    for k, (q, old) in calls.items():
        key, v = get("soul", q)
        docs[key] = v["summary"]
        teams[key] = seat.seats(k[0], old, docs[key])
        visits[key] = {}
        for method in journey.STYLES:
            _, actual = get("route", journey.request(q, method))
            cases[k, method] = actual
            t = actual["transfer"]
            if method.startswith("survey"):
                opened, ft = audit.survey(actual)
            else:
                audit.hauling(actual)
                opened, ft = 0, 40
            entries.append(
                {
                    "level": k[0],
                    "seed": k[1],
                    "method": method,
                    "at": old["at"],
                    "ready": t["at"],
                    "seconds": t["at"] - old["at"],
                    "examined": opened,
                    "feet": ft,
                    "carriedTo": t["ledger"]["remains"],
                    "holder": t["ledger"]["issue"]["holder"],
                    "delivered": int(t["ledger"]["paid"]),
                    "dead": 1,
                }
            )
    pins["distance"] = audit.geometry(cases)
    for q in site.cases(calls):
        k, v = get("at-table", q)
        states = audit.at_table(v, teams[k])
        visits[k][q["group"]] = v | {"summary": docs[k]}
        t = v["transfer"]
        x = t["extra"]
        journeys.append(
            {
                "level": k[0],
                "seed": k[1],
                "timing": q["group"],
                "at": t["at"],
                "elapsed": t["at"] - t["when"],
                "project": t["alert"]["project"],
                "book": t["alert"]["book"],
                "warlockHP": states["warlock"]["hp"],
                "warlock": states["warlock"]["at"],
                "hp": states["cleric"]["hp"],
                "recovery": int(bool(x["rest"])),
                "wizardThird": x["resources"][0][2][2],
                "wizardFifth": x["resources"][0][2][4],
                "patientFirst": x["resources"][1][2][0],
                "patientThird": x["resources"][1][2][2],
            }
        )
    for q in ferry.cases(calls):
        k, v = get("ferry", q)
        t = v["transfer"]
        status = audit.crossing(v)
        landings.append(
            dict(
                level=k[0],
                seed=k[1],
                plan=q["formation"],
                elapsed=t["at"] - t["when"],
                sent=int(t["ledger"]["paid"]),
                **status,
            )
        )
    for k, (q, old) in calls.items():
        x, y, z = compare.local_rows(k, old, docs[k], visits[k])
        rituals.extend(x)
        physical.extend(y)
        workings.extend(z)
        values = compare.thresholds(
            {i: seat.seats(k[0], old, docs[k], i) for i in seat.SWAPS}
        )
        amounts.extend(dict(level=k[0], seed=k[1], **r) for r in values)
    for tag in ("finish", "support"):
        for q in end.cases(calls):
            k, v = get(tag, q | {"recovery": "higher"} if tag == "support" else q)
            row = outcomes.check(v, visits[k], teams[k])
            workings.append([tag, digest(v["q"]), compare.plain(row)])
            if tag == "finish":
                visits[k].setdefault("missions", {})[digest(q)] = v
            else:
                base = visits[k]["missions"][digest(q)]
                require(
                    base["atTable"] == v["atTable"]
                    and base["afterTable"] == v["afterTable"]
                    and base["checkpoint"] == v["checkpoint"],
                    "policy changed the past",
                )
            row["stamp"] = digest(v["q"])
            # One likelihood per complete conditional branch; a scenario count is not a probability.
            physical_costs.append(row)
    scores = outcomes.aggregate(physical_costs)
    require(
        counts
        == {
            "soul": 4,
            "route": 16,
            "at-table": 20,
            "ferry": 16,
            "finish": 48,
            "support": 48,
        }
        and len(rituals) == 4 * len(seat.SWAPS) * len(compare.METHODS)
        and len(physical) == 4 * len(seat.SWAPS) * len(convoy.CASES),
        "missing cases",
    )
    pm = compare.margins(physical, "condition", "toHouse")
    rm = compare.margins(rituals, "choice", "chance")
    pins.update(counts=dict(counts), derived=digest(workings))
    history, shifts = trends.summarize(rm, pm)
    return pins, [
        entries,
        journeys,
        landings,
        physical,
        compare.summarize(pm, "strict"),
        amounts,
        rituals,
        rm,
        compare.summarize(rm, "care"),
        physical_costs,
        scores,
        history,
        shifts,
    ]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr, _ in PROGRAMS.values():
        verify_bundle(root / "vault" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v["q"] == q, "request swapped")
            raw = encode([tag, key, {x: y for x, y in v.items() if x != "q"}])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 250000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "ritual")
        for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            require("q" not in v, "unexpected embedded declaration")
            return v | {"q": q}

        expected, rows = calculate(load)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "ritual" else "")
            and n == len(table)
            and sha((folder / file).read_bytes()) == s
            and data(folder / file)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()}
                for r in table
            ],
            "changed table",
        )
    return expected["counts"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
