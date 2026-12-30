"""Source-bound second departure outcomes. No publication or rank writes."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_report
from . import town_proof as proof
from . import town_recheck as adjust
from . import town_tables as table
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/town-20261222"
COMPRESSED = {"starts", "leaves", "revised", "amendments", "paired"}
TABLES = COMPRESSED | {
    "summary",
    "corrections",
    "recovery",
    "shelter",
    "changes",
    "history",
    "departures",
    "breakdown",
}
INDEPENDENT = 512
ORDER = "self-directed-village-v1"


def rules():
    adventure = "adventure/adventure-pabtso.json"
    sites = {
        "level": "1.5.2",
        "road": "1.6.4.8.0",
        "prompt": "1.6.4.8.2",
        "inspection": "1.6.6.1",
        "snare": "1.6.6.4",
        "pit": "1.6.6.5",
        "lighting": "1.7.3.2",
        "stores": "1.7.4.9.6",
        "barthen": "2.6.4.0",
        "delivery": "2.6.4.2.0",
        "linene": "2.6.6.3",
        "reward": "2.6.6.4",
    }
    pins = {
        k: (adventure, "/adventureData/0/data/" + v.replace(".", "/entries/"))
        for k, v in sites.items()
    }
    for name, idx in (
        ("Armor Class", 12),
        ("Long Rest", 147),
        ("Short Rest", 195),
        ("Knocking Out a Creature", 142),
    ):
        pins[name] = ("variantrules.json", "/variantrule/" + str(idx))
    for name, idx in (
        ("Light", 209),
        ("Healing Word", 180),
        ("Magic Missile", 220),
        ("Shield", 304),
        ("Ray of Frost", 283),
        ("Eldritch Blast", 117),
        ("Sacred Flame", 293),
        ("Feather Fall", 133),
        ("Armor of Agathys", 16),
    ):
        pins[name] = ("spells/spells-xphb.json", "/spell/" + str(idx))
    pins.update(
        {
            "Arcane Recovery": ("class/class-wizard.json", "/classFeature/14"),
            "spellbook": ("class/class-wizard.json", "/classFeature/16"),
            "Cleric": ("class/class-cleric.json", "/classFeature/26"),
            "Pact Magic": ("class/class-warlock.json", "/classFeature/20"),
        }
    )
    sources = {}
    for name, (file, ptr) in pins.items():
        v = read(file, ptr)
        if file.startswith("spells/") or file == "variantrules.json":
            require(v["name"] == name and v["source"] == "XPHB", "different printing")
        sources[name] = [file, ptr, digest(v)]
    return {"sources": sources, "stock": proof.market.prices()}


def dependencies():
    paths = [
        HERE / ("town_" + k + ".py")
        for k in (
            "runs",
            "later",
            "loss",
            "bend",
            "dice",
            "fair",
            "memory",
            "ledger",
            "proof",
            "recheck",
            "tables",
            "report",
        )
    ]
    paths.extend(
        HERE / ("town_" + name + ".js.inc")
        for name in ("access", "bend", "market", "robbery", "supplies", "knockout")
    )
    paths.extend(
        (
            HERE / "town_goods.mjs",
            proof.prior.PUBLIC / "evidence.json",
            HERE / "return_controls.py",
            HERE / "return_openings.py",
            HERE / "return_summary.py",
            HERE / "return_records.py",
            HERE / "return_verify.py",
            HERE / "branch_precision.py",
            HERE / "grid_policy.py",
            HERE / "repeated_scoring.py",
        )
    )
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in paths}


def file(folder, key):
    require(key in TABLES, "unknown sheet")
    return folder / (key + (".csv.gz" if key in COMPRESSED else ".csv"))


def rows(key, folder=PUBLIC):
    return proof.prior.FORMER.read_table(file(folder, key))


def assemble(home, original, work):
    choices, rows0, meta = proof.collect(home, original, work)
    revised, updates = adjust.collect(home, work, meta, rows0)
    return choices, rows0, revised, updates, meta


def emit(out, choices, items, revised, updates, meta):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external run")
    results = table.report(items, choices, updates, revised)
    results.update(starts=choices, leaves=items, revised=revised, amendments=updates)
    require(set(results) == TABLES, "wrong report")
    out.mkdir(exist_ok=True, parents=True)
    meta.update(
        {
            "schema": ORDER,
            "dependencies": dependencies(),
            "pins": rules(),
            "rankEligible": False,
            "scoresWritten": False,
            "policies": table.SCENES,
            "primary": captive_report.primary(proof.prior.public(), meta["geometry"]),
            "tables": [
                save(out, k, v, compress=k in COMPRESSED)
                for k, v in sorted(results.items())
            ],
        }
    )
    (out / "evidence.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n"
    )
    public(out)
    print({k: len(v) for k, v in results.items()}, flush=True)


def public(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    parent = proof.prior.public()
    require(
        meta["schema"] == ORDER
        and meta["dependencies"] == dependencies()
        and meta["pins"] == rules()
        and meta["original"] == parent["protocol"]
        and digest(meta["policies"]) == digest(table.SCENES)
        and meta["scoresWritten"] is False
        and meta["rankEligible"] is False,
        "changed scope",
    )
    require(
        set(meta["blocks"]) == set(meta["geometry"])
        and all(
            m["primary"] == ("alternating" if m["quarantined"] else "square")
            and "alternating" not in m["quarantined"]
            for m in meta["geometry"].values()
        )
        and meta["primary"] == captive_report.primary(parent, meta["geometry"]),
        "unverified distance",
    )
    sizes = Counter()
    for label, (n, h, c, q) in meta["blocks"].items():
        require(n > 0 and len(h) == len(c) == len(q) == 64, "bad program")
        sizes[label.split("/")[0]] += n
    files = {file(folder, k).name: k for k in TABLES}
    require(
        len(meta["tables"]) == len(files)
        and {i for i, _, _ in meta["tables"]} == set(files),
        "incomplete",
    )
    counts = {
        "starts": 4096,
        "revised": 2048,
        "leaves": sum(sizes.values()) - sizes["updated"],
        "amendments": sizes["updated"],
        "summary": 12 * len(table.SCENES),
        "corrections": 12 * len(table.SITES),
        "paired": 4 * INDEPENDENT * len(table.SITES),
    }
    for name, n, h in meta["tables"]:
        key = files[name]
        require(
            sha((folder / name).read_bytes()) == h
            and n == len(rows(key, folder)) == counts.get(key, n) > 0,
            "stale " + key,
        )
    return meta


if __name__ == "__main__":
    home, prior, work, out = (Path(v) for v in sys.argv[1:5])
    emit(out, *assemble(home, prior, work))
