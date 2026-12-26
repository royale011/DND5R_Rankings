"""Rebuild the public 1A evidence without touching any production score."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import custody_after as extra
from . import custody_chamber as chamber
from . import custody_records as ledger
from . import custody_summary as stats
from . import duty_report as previous
from .captive_report import primary
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/custody-20261222"
read_table = previous.read_table
COUNTS = {
    "initial": 3183,
    "initial_totals": 30,
    "banks": 1998,
    "corner": 24,
    "routes": 6414,
    "windows": 6100,
    "guards": 1230,
    "resample": 1536,
    "replicates": 12,
    "rear": 256,
    "visits": 45,
    "retired": 2,
    "summary": 224,
    "changes": 672,
    "history": 257,
    "emergencies": 28,
}
COMPRESSED = {"initial", "banks", "routes", "windows", "guards", "resample"}


def proof():
    root = Path(__file__).parent
    files = [
        previous.PUBLIC / "evidence.json",
        root / "grid_policy.py",
        root / "margin_review.py",
        root / "custody_after.py",
        root / "custody_bank.js.inc",
        root / "custody_bank.py",
        root / "custody_chamber.py",
        root / "custody_lane.py",
        root / "custody_notice.py",
        root / "custody_pool.py",
        root / "custody_prize.js.inc",
        root / "custody_prize.py",
        root / "custody_reach.py",
        root / "custody_records.py",
        root / "custody_repeat.py",
        root / "custody_report.py",
        root / "custody_rules.mjs",
        root / "custody_run.py",
        root / "custody_summary.py",
        root / "custody_turn.js.inc",
        root / "custody_verify.py",
        root / "custody_visit.py",
        root / "custody_walk.js.inc",
    ]
    return {f.name: sha(f.read_bytes()) for f in files}


def sources():
    chosen = {}
    for name, file, key, expected in (
        (
            "watch",
            "adventure/adventure-pabtso",
            "adventureData/0/data/1/entries/7/entries/4/entries/3",
            "H2: Goblin Guard Post",
        ),
        (
            "kennel",
            "adventure/adventure-pabtso",
            "adventureData/0/data/1/entries/7/entries/4/entries/4",
            "H3: Kennel",
        ),
        (
            "prisoner",
            "adventure/adventure-pabtso",
            "adventureData/0/data/1/entries/7/entries/4/entries/7",
            "H6: Goblin Den",
        ),
        ("wolf", "bestiary/bestiary-mm", "monster/425", "Wolf"),
        ("goblin", "bestiary/bestiary-mm", "monster/196", "Goblin"),
        ("chief", "bestiary/bestiary-mm", "monster/197", "Goblin Boss"),
        ("animal", "actions", "action/27", "Influence"),
        ("attitude", "variantrules", "variantrule/116", "Friendly [Attitude]"),
        ("critical", "variantrules", "variantrule/38", "Critical Hit"),
        ("unarmed", "variantrules", "variantrule/225", "Unarmed Strike"),
        ("grapple", "conditionsdiseases", "condition/11", "Grappled"),
        ("down", "conditionsdiseases", "condition/29", "Unconscious"),
        (
            "zero",
            "book/book-xphb",
            "bookData/0/data/1/entries/17/entries/9",
            "Dropping to 0 Hit Points",
        ),
        (
            "speech",
            "book/book-xphb",
            "bookData/0/data/1/entries/16/entries/2/entries/3/entries/2",
            "Communicating",
        ),
        (
            "item",
            "book/book-xphb",
            "bookData/0/data/1/entries/16/entries/2/entries/3/entries/3",
            "Interacting with Things",
        ),
        (
            "pass",
            "book/book-xphb",
            "bookData/0/data/1/entries/16/entries/3/entries/9",
            "Moving around Other Creatures",
        ),
        (
            "leave",
            "book/book-xphb",
            "bookData/0/data/1/entries/16/entries/7/entries/2",
            "Opportunity Attacks",
        ),
        (
            "morale",
            "book/book-xdmg",
            "bookData/0/data/1/entries/9/entries/10",
            "Fight or Flight",
        ),
        (
            "defeat",
            "book/book-xdmg",
            "bookData/0/data/2/entries/9/entries/5",
            "What If Everyone Dies?",
        ),
        (
            "death",
            "book/book-xdmg",
            "bookData/0/data/2/entries/9/entries/2/entries/1",
            "Defeated, Not Dead",
        ),
    ):
        path = file + ".json"
        ptr = "/" + key
        item = read(path, ptr)
        require(item["name"] == expected, "moved source " + name)
        chosen[name] = [path, ptr, digest(item)]
    return chosen


def evidence(home, old, root):
    t = ledger.Check(home, old, root)
    tables = {}
    tables["initial"] = t.initial()
    tables["initial_totals"] = stats.samples(tables["initial"])
    tables["banks"], tables["corner"] = t.banks()
    tables["routes"], tables["windows"] = t.pool()
    tables["emergencies"] = stats.samples(
        [r for r in tables["routes"] if r["hitWindow"]]
    )
    tables["guards"] = extra.guard(t)
    tables["resample"] = extra.samples(t)
    tables["replicates"] = extra.table(tables["resample"])
    tables["rear"] = chamber.check(t)
    tables["visits"], tables["retired"] = extra.meetings(t)
    tables.update(stats.aggregate(tables["routes"]))
    return tables, t


def publish(home, old, root, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()), "external comparison only"
    )
    tables, t = evidence(home, old, root)
    counts = {k: len(v) for k, v in tables.items()}
    print(counts, flush=True)
    require(counts == COUNTS, "incomplete evidence")
    out.mkdir(exist_ok=True, parents=True)
    manifest = t.meta
    manifest.update(
        files=[save(out, k, v, compress=k in COMPRESSED) for k, v in tables.items()],
        sources=sources(),
        basis=proof(),
        rankEligible=False,
        scoresWritten=False,
        primary=primary(t.base, manifest["geometry"]),
    )
    (out / "evidence.json").write_text(
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    )
    public(out)


def public(folder=PUBLIC):
    prior = previous.public()
    meta = json.loads((folder / "evidence.json").read_text())
    expected = {
        k + ".csv" + (".gz" if k in COMPRESSED else ""): n for k, n in COUNTS.items()
    }
    totals = Counter()
    for key, (count, h) in meta["batches"].items():
        require(count > 0 and len(h) == 64, "bad raw receipt")
        totals[key.split("/")[0]] += count
    require(
        totals
        == {
            "watch": 3238,
            "reach": 348,
            "ledge": 333,
            "line": 1332,
            "last": 24,
            "pool": 6414,
            "guard": 1230,
            "repeat": 1536,
            "rear": 256,
            "visits": 135,
        }
        and len(meta["files"]) == len(expected)
        and {name: n for name, n, _ in meta["files"]} == expected
        and meta["rankEligible"] is False
        and meta["scoresWritten"] is False
        and set(meta["geometry"]) == set(meta["batches"])
        and meta["basis"] == proof()
        and meta["sources"] == sources()
        and all(
            v["primary"] == ("alternating" if v["quarantined"] else "square")
            and "alternating" not in v["quarantined"]
            for v in meta["geometry"].values()
        )
        and primary(prior, meta["geometry"]) == meta["primary"],
        "invalid custody proof",
    )
    for name, n, h in meta["files"]:
        path = folder / name
        require(
            sha(path.read_bytes()) == h and len(read_table(path)) == n,
            "different " + name,
        )
    return meta


if __name__ == "__main__":
    publish(*(Path(s) for s in sys.argv[1:5]))
