"""Rebuild public evidence from paid, paired replays. No changes to any score."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import interpret_census as census
from . import interpret_group as group
from . import interpret_mix as languages
from . import interpret_results as results
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/interpreter-20261220"
HERE = Path(__file__).parent
PINS = HERE / "interpret_sources.json"
COMPRESSED = {
    "roster",
    "batches",
    "opposite",
    "path",
    "loss",
    "healing",
    "assignments",
    "overlap",
    "availability",
}


def scripts():
    return {f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("interpret_*.py"))}


def verify():
    results.old.verify()
    results.old.public()
    source = json.loads(PINS.read_bytes())
    for path, h in source["files"].items():
        require(sha((ROOT / path).read_bytes()) == h, "stale input " + path)
    for file, p, h in source["references"]:
        require(digest(read(file, p)) == h, "changed evidence " + file + p)


def public(folder=PUBLIC):
    info = json.loads((folder / "audit.json").read_bytes())
    require(
        info["source"] == sha(PINS.read_bytes())
        and info["code"] == scripts()
        and info["rankEligible"] is False,
        "rebuild interpretation study",
    )
    require(info["files"] and len({r[0] for r in info["files"]}) == len(info["files"]), "empty inventory")
    for file, n, h in info["files"]:
        require(n > 0 and sha((folder / file).read_bytes()) == h, "changed evidence " + file)
    return info


def select(grids):
    require(
        grids
        and all(
            g["primary"] in ("square", "alternating")
            and not (set(g["quarantined"]) - {"square"})
            and (g["primary"] == "alternating") == bool(g["quarantined"])
            for g in grids
        ),
        "unusable ruler",
    )
    return "alternating" if any(g["quarantined"] for g in grids) else "square"


def build(paths, health, work, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT)
        and not work.resolve().is_relative_to(ROOT),
        "external report only",
    )
    verify()
    initial = scripts()
    jobs, _, _, _ = census.bank.trial.load(paths, health, "whole")
    _, field = census.bank.trial.base.trials.day.fields()
    keys = [k for k, _ in jobs]
    tables = defaultdict(list)
    tables["history"] = census.csvrows(results.old.PUBLIC / "consent/history.csv")
    start = len(tables["history"])
    source = census.catalogue(paths[0], work / "cards", keys, tables)
    stats = {}
    stats["communication"] = results.panel(work, "price", tables)
    print("paired", stats["communication"], flush=True)
    stats["roster"] = census.survey(work / "bank", keys, tables)
    print("whole", stats["roster"], flush=True)
    stats["options"] = census.powers(work / "tools", work / "bank", keys, tables)
    stats["banner"] = group.recovery(work / "recovery", tables)
    stats["languages"] = languages.speaker_table(work / "language", work / "fresh", tables)
    grids = [field] + [r["primary"] for r in stats.values()]
    primary = select(grids)
    results.old.compare(tables)
    history = tables["history"][start:]
    require(
        sum(v["opposite-up"] + v["opposite-down"] for v in history) == len(tables["opposite"]),
        "lost reversal",
    )
    require(initial == scripts(), "files changed while validating")
    out.mkdir()
    files = []
    for k, data in sorted(tables.items()):
        require(data and all(tuple(r) == tuple(data[0]) for r in data), "mixed columns " + k)
        files.append(save(out, k, data, compress=k in COMPRESSED))
    report = {
        "source": sha(PINS.read_bytes()),
        "code": initial,
        "rankEligible": False,
        "primary": primary,
        "field": field,
        "trials": stats,
        "cards": source,
        "files": files,
        "comparisons": sum(r["n"] for r in history),
        "reversed": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
    (out / "audit.json").write_text(json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    print(primary, report["comparisons"], report["reversed"], report["both"])


if __name__ == "__main__":
    *paths, health, work, out = map(Path, sys.argv[1:])
    build(paths, health, work, out)
