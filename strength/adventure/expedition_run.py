"""Verify all approaches; continue only live parties that actually withdrew."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

from . import expedition_edition as edition
from . import stone_days as old
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

SCRIPT = HERE / "expedition_replay.mjs"
REPORT = ROOT / "docs/work-notes/adventure-policy-evidence/expedition-20261214"
MODES = ("ordinary", "react", "hurry")


def eligible():
    prior, sample = old.bounds.read_inputs(old.edition.VOLUME)
    judged = json.loads((old.edition.VOLUME / "bounded.json").read_bytes())
    unclosed = old.regroup_state.pending(sample, judged)
    pending = json.loads((old.edition.VOLUME / "open.json").read_bytes())[
        "observations"
    ]
    require(
        [r["witness"] for r in unclosed] == [r["prior"] for r in pending]
        and len(pending) == 90,
        "stale boundaries",
    )
    require(
        prior["plan"]["editions"]
        == {x: edition.REACTIVE if x == "react" else old.edition.FRONT for x in MODES},
        "wrong parent",
    )
    selected = {
        (r["choice"], r["seed"])
        for r in pending
        if r["allOutside"]
        and r["attempts"] == 4
        and not r["entrants"]
        and all(p[1] == 20 and p[2] > 0 for p in r["positions"].values())
    }
    require(
        Counter(k for k, v in selected) == {"ordinary": 22, "react": 3, "hurry": 10},
        "different eligible parties",
    )
    return sample, selected


def check(front, prior, selected):
    before = {
        r["seed"]: r
        for r in map(
            json.loads, (old.PUBLIC / "prefix.jsonl").read_bytes().splitlines()
        )
    }
    for a, b in zip(front, prior, strict=True):
        k = (b["choice"], b["seed"])
        require(
            (a["choice"], a["seed"]) == k
            and a["hp"] == b["hp"]
            and a["dead"] == b["dead"],
            "changed roster at " + str(k),
        )
        if k[0] == "ordinary":
            require(a["prefix"] == before[k[1]]["events"], "altered ordinary history")
        if k in selected:
            require(
                a["stop"] == "regroup-at-outer-edge"
                and a["at"] < b["end"]
                and a["positions"] == [20] * 4
                and not a["entry"]
                and a["doors"]["barred"]
                and min(a["hp"]) > 0,
                "unverified handover",
            )
        else:
            require(
                a["stop"] == b["stop"] and a["at"] == b["end"],
                "unrelated trajectory changed " + str(k),
            )


def launch(work, workers=1):
    work = Path(work).resolve()
    require(
        not work.is_relative_to(ROOT) and not work.exists(),
        "fresh external directory required",
    )
    work.mkdir(parents=True)
    base = edition.parent.build(work / "original")
    reaction = edition.alternative(work)
    default = edition.build(work, base)
    reactive = edition.build(work, base, reactive=reaction)
    paths = {"ordinary": default, "react": reactive, "hurry": default}
    policies = json.loads(
        subprocess.check_output([*old.NODE, SCRIPT, default, "list", "[]"])
    )
    plans = list(policies)
    prior, selected = eligible()
    print(
        "episodes",
        len(prior),
        "plans",
        len(plans),
        "eligible",
        len(selected),
        flush=True,
    )
    observed = []
    for choice, path in paths.items():
        arms = [
            {"choice": choice, "seed": p["seed"], "plan": "outfitted"}
            for p in prior
            if p["choice"] == choice
        ]
        results = old.jobs(
            [*old.NODE, str(SCRIPT), str(path), "front"], arms, workers, 6
        )
        observed.extend(results)
        print(choice, "first", len(results), flush=True)
    check(observed, prior, selected)
    write(work / "front.jsonl", old.lines(observed))
    journeys = []
    for choice, path in paths.items():
        active = [n for mode, n in sorted(selected) if mode == choice]
        batch = [
            {"choice": choice, "seed": n, "plan": p} for p in plans for n in active
        ]
        part = old.jobs(
            [*old.NODE, str(SCRIPT), str(path), "journey"], batch, workers, 2
        )
        require(
            [(r["seed"], r["plan"]) for r in part]
            == [(x["seed"], x["plan"]) for x in batch],
            "wrong order",
        )
        verify_bundle(path, path.name)
        write(work / (choice + ".jsonl"), old.lines(part))
        journeys.extend(part)
        print(choice, "follow-up", len(part), flush=True)
    write(
        work / "run.json",
        encode(
            {
                "editions": {k: p.name for k, p in paths.items()},
                "base": edition.BASE,
                "policies": policies,
                "order": plans,
                "openings": digest(observed),
                "journeys": digest(journeys),
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    launch(args.work, args.workers)
