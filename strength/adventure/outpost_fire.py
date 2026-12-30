"""Stress test only. A compact, visible group exposed before its first turn."""

import argparse
import json
from pathlib import Path

from . import outpost_trials as main
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = main.LAB
POLICIES = ("interrupt", "reserve")


def driver():
    # Import the trigger in each addressed native bundle, not a separate
    # hook with its own WeakMap. No activation outside an actual cast.
    source = main.driver()
    file = source["driver.mjs"].decode()
    prefix = file[: file.index("  const prefix={actions:")]
    prefix = prefix.replace(
        "const { openWorkshopExit }", "const { openWorkshopExit,atTrigger }"
    )
    source["driver.mjs"] = (
        "import {injureAtZero} from './life_runtime.mjs';\n"
        + prefix
        + (HERE / "outpost_fire.js.inc").read_text()
        + "\n}\nfor(const q of JSON.parse(jobs))console.log(JSON.stringify(gzipSync(JSON.stringify(run(q,'usual'))).toString('base64')));\n"
    ).encode()
    source["life_runtime.mjs"] = (main.sim.HERE / "life_runtime.mjs").read_bytes()
    return source


def requests(who, policy):
    return [{**q, "policy": policy} for q in main.queries(who, n=main.N)]


def actor(parent):
    files = LAB.base.files(parent)
    files["workshop_exit.mjs"] += b"\nexport {atTrigger};\n"
    return LAB.base.seal(parent.parent, files)


def run(root, out, workers):
    require(
        not root.is_relative_to(ROOT)
        and not out.exists()
        and not out.is_relative_to(ROOT),
        "external only",
    )
    out.mkdir()
    parents = json.loads((root / "design.json").read_bytes())
    entry = LAB.base.seal(out, driver()) / "driver.mjs"
    notes = []
    for who in main.SEATS:
        base = root / "bases/workshop_exit" / parents["versions"][who]
        verify_bundle(base, base.name)
        folder = actor(base)
        qs = [q for policy in POLICIES for q in requests(who, policy)]
        results = main.execute(entry, folder, qs, workers)
        write(out / (who + ".jsonl"), LAB.stone_days.lines(results))
        notes.append([who, folder.name, digest(results)])
        print(who, len(results), flush=True)
    write(
        out / "manifest.json",
        encode({"rankEligible": False, "driver": entry.parent.name, "groups": notes}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.base.resolve(), args.out.resolve(), args.workers)
