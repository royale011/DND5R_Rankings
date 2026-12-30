"""Previous forced return, changed ruling. No assignment uses future rolls."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grasp_edition as edition
from . import vigil_ledger as previous
from . import vigil_partners as shared
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = previous.PUBLIC.with_name("grasp-20261216")
RULES = ("closed", "force", "hard", "song", "hard-song")


def configuration(code, guard):
    return {
        "guard": guard,
        "song": "song" in code,
        "rage": code != "quiet",
        "rule": (
            "closed"
            if code == "closed"
            else "hard" if code.startswith("hard") else "force"
        ),
    }


def settings(side):
    yield "Ref" if side else "Wizard", None, RULES
    if side:
        yield "Barbarian", edition.BAR, (*RULES, "quiet")
        yield "Alternate", edition.ALT, ("closed", "force", "song")


def foundations():
    data = json.loads((previous.PUBLIC / "inputs.json").read_bytes())
    for (m, side, _, _, native, cases), (r, ref, _, uid, _) in zip(
        shared.schedule(), data["runs"]["healed"][1], strict=True
    ):
        require((r, ref) == (m, side), "changed earlier actors")
        yield m, side, uid, native, cases


def schedule():
    for m, side, uid, native, cases in foundations():
        jobs = []
        for arm, plan, q, _ in cases:
            if arm != "hand" or plan != "pair":
                continue
            for role, pick, codes in settings(side):
                for team in ("guest", "guard"):
                    if role == "Alternate" and team == "guard":
                        continue
                    for code in (RULES if team == "guard" else codes):
                        trial = deepcopy(q)
                        if pick:
                            trial["world"]["subject"] = pick
                        trial["world"]["situation"]["grasp"] = configuration(
                            code, team == "guard"
                        )
                        jobs.append((arm, role, team, code, trial))
        yield m, side, uid, native, jobs


def protocol():
    return {
        "rankEligible": False,
        "source": sha((previous.PUBLIC / "summary.json").read_bytes()),
        "implementation": {
            k: sha((HERE / k).read_bytes())
            for k in (*edition.NEW, "grasp_trials.py", "grasp_edition.py")
        },
    }


def execute(src, out, workers):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new external path",
    )
    out.mkdir(parents=True, exist_ok=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "incompatible resume")
    heads = []
    for m, side, uid, native, cases in schedule():
        program = edition.build(src, out, uid, native)
        pins = []
        for i in range(0, len(cases), 60):
            jobs = [entry[-1] for entry in cases[i : i + 60]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = shared.main.parent.transport.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            a, b, result = json.loads(dest.read_bytes())
            require(
                len(result) == len(jobs) and a == digest(jobs) and b == digest(result),
                "unverified batch",
            )
            pins.append([a, b])
            print(m, side, i + len(jobs), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, side, uid, program.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.dest.resolve(), a.workers)
