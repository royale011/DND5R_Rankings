"""Publish only reconcilable observations, never rankings or raw source books."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import interpret_report as parent
from . import patrol_review
from . import sortie_board as board
from . import sortie_results as results
from .chain_catalog import read, require
from .chapter_trials import save
from .grid_policy import MODES, choose
from .live_pilot import sha
from .validation import digest
from .watch_signal import ROAD

HERE = Path(__file__).parent
PINS = HERE / "sortie_sources.json"
PUBLIC = parent.PUBLIC.parent / "sortie-20261220"
SMALL = {"history", "lock", "defence", "repeat", "briefing", "comparisons", "replication"}


def scripts():
    return {f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("sortie_*.py"))}


def verify():
    parent.verify()
    parent.public()
    patrol_review.public()
    pins = json.loads(PINS.read_bytes())
    for filename, code in pins["files"].items():
        require(sha((ROOT / filename).read_bytes()) == code, "changed receipt " + filename)
    for f, key, h in pins["references"]:
        require(digest(read(f, key)) == h, "changed source " + f + key)
    return pins


def public(folder=PUBLIC):
    info = json.loads((folder / "audit.json").read_bytes())
    require(
        info["code"] == scripts()
        and info["input"] == sha(PINS.read_bytes())
        and info["rankEligible"] is False,
        "stale resumption",
    )
    for file, n, code in info["files"]:
        require(n and sha((folder / file).read_bytes()) == code, "changed table " + file)
    return info


def geometry():
    checks = {m: {"all": ROAD} for m in MODES}
    details = {}

    def examine(mode, key, base):
        details[mode] = board.audit(mode, base)

    return {"selection": choose(checks, examine), "floor": details}


def check_contacts(tables):
    # Same openings and same payment, no merging of the two room orders.
    for label in ("pilot", "roster"):
        a = {(r["identity"], r["variant"], r["mode"], r["plan"]): r for r in tables[label]}
        for (name, v, m, plan), r in a.items():
            base = a[name, v, m, "old"]
            wait = a[name, v, m, "wait"]
            require(
                r["n"] == 572 and r["team"] + r["open"] + r["dead"] == 2288 and r["joined"] >= base["joined"],
                "missing subjects",
            )
            if plan in ("fork", "gate", "treat", "clearGate", "treatClear"):
                require(
                    r["paid"] == wait["capable"] <= wait["out"] and r["restored"] == wait["restored"],
                    "unexplained return",
                )
            if plan in ("wait", "concentration"):
                require(not r["returnMet"] and not r["paid"], "alliance from another location")
    require(
        len(tables["roster"]) == 548 * 2 * len(results.ARM)
        and len(tables["pilot"]) == 15 * 2 * len(results.ARM),
        "unknown panel",
    )


def build(paths, health, earlier, work, out):
    require(
        not out.exists()
        and all(not x.resolve().is_relative_to(ROOT.resolve()) for x in (earlier, work, out)),
        "external room required",
    )
    pins = verify()
    code = scripts()
    trial = results.trials.bank.trial
    jobs, *_ = trial.load(paths, health, "whole")
    keys = [k for k, _ in jobs]
    tables = defaultdict(list)
    tables["history"] = results.rows(patrol_review.PUBLIC / "look/history.csv")
    start = len(tables["history"])
    grid = geometry()
    print("board", grid, flush=True)
    focus = results.pilot(work / "checks", earlier, keys, tables)
    fresh = results.fresh(work / "repeat", tables)
    print("sample", focus, fresh, flush=True)
    primary = results.full(work / "verified", earlier, keys, tables)
    check_contacts(tables)
    print("roster", primary, flush=True)
    probability = results.disclosure(trial.load(paths, health, "old"), earlier, tables)
    for k, meta in (("pilot", focus), ("new", fresh), ("full", primary)):
        require(meta["raw"] == pins["observations"][k], "different " + k + " runs")
    parent.results.old.compare(tables)
    history = tables["history"][start:]
    reversals = tables.get("opposite", [])
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in history) == len(reversals),
        "missing direction change",
    )
    require(scripts() == code, "mixed simulator versions")
    out.mkdir()
    files = []
    for name, rows in sorted(tables.items()):
        if name in ("opposite", "comparisons") and not rows:
            continue
        require(rows and all(tuple(r) == tuple(rows[0]) for r in rows), "mixed columns " + name)
        files.append(save(out, name, rows, compress=name not in SMALL))
    info = {
        "rankEligible": False,
        "input": sha(PINS.read_bytes()),
        "code": code,
        "files": files,
        "grid": grid,
        "roll": probability,
        "pilot": focus,
        "new": fresh,
        "full": primary,
        "comparisons": sum(r["n"] for r in history),
        "reversals": len(reversals),
        "both": sum(r["both"] for r in reversals),
    }
    (out / "audit.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    print(info["comparisons"], info["reversals"], info["both"], len(files))


if __name__ == "__main__":
    *paths, health, earlier, work, out = map(Path, sys.argv[1:])
    build(paths, health, earlier, work, out)
