"""Start two feasible spells at the same paid B6 return. No automatic passage."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import attempt_trials as first
from . import backup_trials as trials
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

NAMES = ("backup_scout.mjs", "backup_scout_probe.mjs")
SPELLS = ("Invisibility", "Polymorph")


def build(engines, path, base, native):
    verify_bundle(engines / base, base)
    clone(engines, path, native)
    files = first.parent.reach_edition.load(engines / base)
    for f in NAMES:
        files[f] = (HERE / f).read_bytes()
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {bindReturn}",
                "import {alternative} from './backup_scout.mjs';\nimport {bindReturn}",
            ),
            (
                "const rally=bindRally",
                "const recon=alternative(h);\n  const rally=bindRally",
            ),
            ("    report,rally,relief,", "    report,rally,relief,detour:recon.read,"),
            (
                "adapters: [...relief.adapters,",
                "adapters: [...recon.adapters,...relief.adapters,",
            ),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "export function playCove(s,{",
                "import {spend} from './backup_scout.mjs';\nexport function playCove(s,{detour,",
            ),
            (
                "  if(takeSecond&&!s.view('wizard')",
                "  if(detour){spend(s,detour);return end();}\n  if(takeSecond&&!s.view('wizard')",
            ),
        ],
    )
    return seal(path, files)


def groups(pilot=False):
    for m, ref, base, native, jobs in trials.groups():
        batch = []
        for q in jobs:
            if (
                q["label"] != "confirmation"
                or q["world"]["survey"]
                or q["world"]["situation"]["backup"] != "stay"
            ):
                continue
            for spell in SPELLS:
                v = deepcopy(q)
                v["world"]["situation"].pop("backup")
                v["policy"]["detour"] = spell
                batch.append(v)
        require(len(batch) == 128, "wrong cohort")
        yield m, ref, base, native, batch[:2] if pilot else batch


def run(engines, path, workers, pilot):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(engines)
        and not (path / "complete.json").exists(),
        "separate results",
    )
    path.mkdir(exist_ok=True, parents=True)
    data = []
    for m, ref, base, native, jobs in groups(pilot):
        child = build(engines, path, base, native)
        pins = []
        for start in range(0, len(jobs), 64):
            batch = jobs[start : start + 64]
            file = path / f"{child.name}-{start}.json"
            if not file.exists():
                values = first.driver.jobs(
                    [*first.driver.NODE, str(child / "backup_scout_probe.mjs")],
                    batch,
                    workers,
                    2,
                )
                write(file, encode([digest(batch), digest(values), values]))
            a, b, values = json.loads(file.read_bytes())
            require(
                a == digest(batch)
                and b == digest(values)
                and len(batch) == len(values),
                "partial spell receipts",
            )
            pins.append(b)
        print(m, ref, len(jobs), flush=True)
        data.append([m, ref, base, child.name, pins])
    write(path / "complete.json", encode([pilot, data]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers, a.pilot)
