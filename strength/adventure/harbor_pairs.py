"""Level 10, two actual support lineups. Outcome and unresolved contact are separate."""

import argparse
import json
from pathlib import Path

from . import course_report as records
from . import course_trials as pilot
from . import harbor_teams as team
from . import harbor_trials as trial
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

BATCHES = (7654109, 7920629)
HOSTS = ("mixed", "bard")
EXTRA = {
    "side-door": ({"sideDoor": "exposed"}, {}),
    "lair": ({"b13Cover": "three-quarters"}, {}),
    "unknown": ({"corridor": "unmeasured"}, {}),
    "one-chance": ({}, {"feedbackStyle": "once"}),
    "no-rest": ({}, {"rest": False}),
    "no-note": ({}, {"notes": "view"}),
}
PROBES = (
    team.REF,
    "Bard:10:0:0:0:0",
    "Wizard:10:0:0:0:0",
    "Warlock:10:0:0:0:0",
    "Cleric/Light Domain/XPHB:10:0:0:0:0",
    "Sorcerer/Draconic Sorcery/XPHB:10:0:0:0:0",
)


def case(n, who, host, f, setting="regular"):
    # Both lineups face the same conditions, with the same actor or Ref.
    # Choice of preparation is made before the observation and never reads a DC.
    require(host in HOSTS and 0 <= f < 6, "unsupported support")
    base = next(q for q in pilot.cases(n) if q["label"] == "standard")
    world, policy = ({}, {}) if setting == "regular" else EXTRA[setting]
    partner = team.BARDS[f] if host == "bard" else team.REF
    return {
        "label": setting,
        "world": dict(
            base["world"], subject=who, partner=partner, prepareWater=False, **world
        ),
        "policy": {**base["policy"], "firePlan": "enter", "rain": "save", **policy},
    }


def schedule(subjects):
    jobs = []
    for i, first in enumerate(BATCHES):
        for j in range(6):
            n = first + j
            f = j if i == 0 else 5 - j
            for host in HOSTS:
                for who in subjects:
                    jobs.append(case(n, who, host, f))
                    if who in PROBES:
                        jobs.extend(case(n, who, host, f, k) for k in EXTRA)
    return jobs


def run(work, main, source, panel, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "teams.json").exists(),
        "external work required",
    )
    work.mkdir(parents=True, exist_ok=True)
    index = json.loads((records.PUBLIC / "inputs.json").read_bytes())
    selected = trial.edition.PARENTS["Warlock"]
    parent = trial.edition.scenario(main, main / selected, selected)
    groups = team.build(work, parent, source, index["registry"]["packs"], panel=panel)
    inputs = []
    for i, group in enumerate(groups):
        jobs = schedule(group["subjects"])
        stage = work / group["edition"]
        h = group["native"]
        verify_bundle(work / h, h)
        print(i + 1, len(jobs), stage.name, flush=True)
        raw = work / (stage.name + ".jsonl")
        if raw.exists():
            values = list(map(json.loads, raw.read_bytes().splitlines()))
        else:
            values = trial.runner.jobs(
                [*trial.runner.NODE, str(stage / "verify.mjs"), str(stage)],
                jobs,
                workers,
                2,
            )
        require(
            len(values) == len(jobs)
            and all(
                (x["seed"], x["label"], x["team"]["subject"], x["team"]["partner"])
                == (
                    q["world"]["seed"],
                    q["label"],
                    q["world"]["subject"],
                    q["world"]["partner"],
                )
                for x, q in zip(values, jobs, strict=True)
            ),
            "wrong support or seed",
        )
        verify_bundle(work / h, h)
        verify_bundle(stage, stage.name)
        if not raw.exists():
            write(raw, trial.runner.lines(values))
        inputs.append(dict(group, plan=digest(jobs), records=digest(values)))
    write(
        work / "teams.json",
        encode(
            {
                "parent": parent.name,
                "sources": digest(index["registry"]),
                "groups": inputs,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("day", type=Path)
    p.add_argument("party", type=Path)
    p.add_argument("panel", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(
        a.work.resolve(),
        a.day.resolve(),
        a.party.resolve(),
        a.panel.resolve(),
        a.workers,
    )
