"""Fixed inputs, independent trace verification and a whole-batch geometry decision."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import afterguard_report as parent
from . import cordon_payments as recovery
from . import cordon_tables as workshop
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS
from .sortie_results import rows
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = parent.PUBLIC.parent / "cordon-20261220"
PINS = HERE / "cordon_sources.json"
SMALL = {"time", "teams", "loss", "paired", "direction", "history", "countered", "interactions", "matched"}
TABLES = SMALL | {
    "station",
    "bridge",
    "treatment",
    "recovery",
    "cases",
    "engagement",
    "spending",
    "before",
    "resources",
}


def code():
    return {
        file.name: sha(file.read_bytes())
        for file in sorted(HERE.glob("cordon_*"))
        if file.name != PINS.name and file.suffix in (".py", ".mjs", ".inc")
    }


def verify():
    parent.verify()
    parent.public()
    pins = json.loads(PINS.read_bytes())
    for f, q, h in pins["references"]:
        require(digest(read(f, q)) == h, "source changed " + f + q)
    for f, h in pins["files"].items():
        require(sha((ROOT / f).read_bytes()) == h, "version changed " + f)
    return pins


def public(folder=PUBLIC):
    note = json.loads((folder / "audit.json").read_bytes())
    require(
        note["code"] == code() and note["pins"] == sha(PINS.read_bytes()) and note["rankEligible"] is False,
        "stale result",
    )
    names = set()
    for f, n, h in note["tables"]:
        require(f not in names and n > 0 and sha((folder / f).read_bytes()) == h, "receipt " + f)
        names.add(f)
    require(names == {name + (".csv" if name in SMALL else ".csv.gz") for name in TABLES}, "partial report")
    return note


def history(tables):
    a = tables["direction"]
    tables["history"] = rows(parent.PUBLIC / "history.csv")
    for name in ("score", "achieved", "condition"):
        selected = [
            r
            for r in a
            if (
                r["metric"] == "score"
                if name == "score"
                else r["metric"]
                in (
                    ("pillar", "escape", "suppress", "fifth", "later")
                    if name == "achieved"
                    else ("dead", "allUp")
                )
            )
        ]
        c = Counter(r["label"] for r in selected)
        require(sum(c.values()) == sum(c[k] for k in LABELS), "unknown reversal")
        tables["history"].append({"scope": "cordon-" + name, "n": len(selected), **{k: c[k] for k in LABELS}})
    require(sum(x["n"] for x in tables["history"][-3:]) == len(a), "lost comparison")
    rev = [r for r in a if r["label"].startswith("opposite")]
    return {"total": len(a), "opposite": len(rev), "both": sum(r["both"] for r in rev)}


def transitions(tables):
    # One turn of burn, a later death, and the other side of the swap
    # cannot be treated as independent victories.
    paired = defaultdict(dict)
    for r in tables["cases"]:
        if r["gate"] in ("now", "one"):
            paired[r["mode"], r["gate"], r["who"], r["sample"], r["seed"]][r["plan"]] = r
    require(len(paired) == 1024, "incomplete intervention set")
    measures = defaultdict(Counter)
    pairs = [
        ("plain", "save"),
        ("plain", "rite"),
        ("plain", "pray"),
        ("plain", "defer"),
        ("plain", "wave"),
        ("bare", "pray"),
        ("save", "call"),
        ("save", "last"),
        ("rite", "funded"),
        ("funded", "signal"),
        ("call", "signal"),
    ]
    for (mode, gate, who, sample, _), arms in sorted(paired.items()):
        for old, new in pairs:
            first, second = arms[old], arms[new]
            require(first["entered"] == second["entered"], "missing entry")
            x = measures[mode, gate, who, sample, old, new]
            x["n"] += 1
            if not first["entered"]:
                continue
            x["reached"] += 1
            for k in ("dead", "allUp", "pillar", "escape", "suppress"):
                delta = second[k] - first[k]
                x[k + "More"] += int(delta > 0)
                x[k + "Less"] += int(delta < 0)
                x[k + "Change"] += delta
            x["bothKnown"] += int(not first["open"] and not second["open"])
            x["knownImprovement"] += int(second["low"] > first["high"])
            x["knownLoss"] += int(first["low"] > second["high"])
            x["opposed"] += int(second["dead"] < first["dead"] and second["pillar"] < first["pillar"])
    names = [
        "n",
        "reached",
        *[
            a + b
            for a in ("dead", "allUp", "pillar", "escape", "suppress")
            for b in ("More", "Less", "Change")
        ],
        "bothKnown",
        "knownImprovement",
        "knownLoss",
        "opposed",
    ]
    for (m, g, w, s, a, z), v in sorted(measures.items()):
        tables["interactions"].append(
            {"mode": m, "gate": g, "who": w, "sample": s, "old": a, "new": z, **{n: v[n] for n in names}}
        )


def build(earlier, work, out):
    require(
        not out.exists()
        and all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (earlier, work, out)),
        "external folders",
    )
    pins = verify()
    start = code()
    tables = defaultdict(list)
    clock = recovery.combine(work, tables)
    require(clock == pins["clock"], "unregistered healers")
    print("station complete", clock, flush=True)
    chamber = workshop.process(earlier, work, tables)
    require(chamber["files"] == pins["runs"], "different replays")
    transitions(tables)
    reversals = history(tables)
    grid = parent.parent.geometry()
    require(start == code() and set(tables) == TABLES, "mixed versions")
    out.mkdir()
    files = []
    for name, items in sorted(tables.items()):
        require(items and all(tuple(r) == tuple(items[0]) for r in items), "column mismatch " + name)
        files.append(save(out, name, items, compress=name not in SMALL))
    note = {
        "rankEligible": False,
        "pins": sha(PINS.read_bytes()),
        "code": start,
        "tables": files,
        "clock": clock,
        "chamber": chamber,
        "stationGrid": grid,
        "directions": reversals,
    }
    (out / "audit.json").write_text(json.dumps(note, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    public(out)
    print(chamber["counts"], reversals, chamber["grid"], len(files), flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
