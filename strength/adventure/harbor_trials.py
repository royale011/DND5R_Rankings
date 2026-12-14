"""Current 2D entry. Use one real playthrough for the main card and pressure check."""

import argparse
import json
import shutil
from pathlib import Path

from . import course_party as guests
from . import course_report as ledger
from . import course_roster as roster
from . import course_trials as pilot
from . import harbor_edition as edition
from . import return_clock as clock
from . import stone_days as runner
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

ACTIVE = ("active", "private", "keep-door", "no-rest", "four", "four-standard")
EXTRA = (7248199, 7407251)
HANDOVER = {
    "split": {"cargo": "split", "carrier": "cleric"},
    "prior-handoff": {"carrier": "cleric"},
    "village-handoff": {"carrier": "cleric", "cargo": "at-home"},
    "one-installed": {"installCount": 1},
    "none-installed": {"install": False},
    "split-at-sunset": {"cargo": "split", "carrier": "cleric", "returnDelay": 6651},
    "exact-install": {"returnDelay": 3046},
    "before-install": {"returnDelay": 3045},
}


def individual():
    # Compare original seeds first. A change in the last 35% must be
    # explainable from a dated departure followed by both installations.
    jobs = pilot.requests()
    jobs.extend(
        q for q in clock.requests() if q["world"]["nightfall"] == clock.NIGHT - 28800
    )
    for start in EXTRA:
        for n in range(start, start + 8):
            sample = next(
                q for q in clock.conditions(n) if q["label"] == "four-standard"
            )
            for label, variant in HANDOVER.items():
                # With a three-hour external response and this opening, the
                # measured installation fell at t=58154 in the timing pilot.
                base = (
                    next(q for q in clock.conditions(n) if q["label"] == "three")
                    if label.endswith("-install")
                    else sample
                )
                jobs.append(
                    dict(base, label=label, policy=dict(base["policy"], **variant))
                )
    require(
        len({(r["label"], r["world"]["seed"]) for r in jobs}) == len(jobs),
        "duplicate opening",
    )
    return jobs


def group(picks):
    out = roster.schedule(picks)
    for n in roster.SEEDS:
        for q in clock.conditions(n):
            if q["label"] in ("four", "four-standard"):
                for pick in picks:
                    out.append(dict(q, world=dict(q["world"], subject=pick)))
    return out


def clone(src, dest, stamp):
    require(
        len(stamp) == 64 and all(c in "0123456789abcdef" for c in stamp),
        "unsafe bundle path",
    )
    keys = verify_bundle(src / stamp, stamp)
    target = dest / stamp
    if not target.exists():
        for key in [*keys, "manifest.json"]:
            file = target / key
            file.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src / stamp / key, file)
    verify_bundle(target, stamp)
    return target


def execute(work, folder, requests, workers):
    case = folder.name
    verify_bundle(folder, case)
    data = work / (case + ".jsonl")
    if data.exists():
        raw = list(map(json.loads, data.read_bytes().splitlines()))
    else:
        raw = runner.jobs(
            [*runner.NODE, str(folder / "verify.mjs"), str(folder)],
            requests,
            workers,
            3,
        )
    require(
        len(raw) == len(requests)
        and all(
            (r["label"], r["seed"], r["route"].get("assignment", {}).get("subject"))
            == (q["label"], q["world"]["seed"], q["world"].get("subject"))
            for r, q in zip(raw, requests, strict=True)
        ),
        "incomplete or confused batch",
    )
    verify_bundle(folder, case)
    if not data.exists():
        write(data, runner.lines(raw))
    return {"edition": case, "plan": digest(requests), "records": digest(raw)}


def run(work, workers, existing=None, cards=None):
    require(
        not work.is_relative_to(ROOT) and not (work / "completed.json").exists(),
        "fresh external run required",
    )
    work.mkdir(exist_ok=True, parents=True)
    historical = json.loads((ledger.PUBLIC / "inputs.json").read_bytes())
    inputs = historical["registry"]
    require(
        (existing is None) != (cards is None),
        "choose one verified source for the roster",
    )
    if existing:
        clone(existing / "day", work, guests.REFERENCE)
        branches = {
            name: edition.scenario(work, clone(existing / "day", work, h), h)
            for name, h in edition.PARENTS.items()
        }
    else:
        rows, remaining = guests.selection(cards)
        require(inputs["unbound"] == digest(remaining), "different roster")
        branches = edition.build(work)
        authority = guests.party.build(work, list(rows), subclass_registry=True)
        packs, choices = guests.create(work, work, authority, rows)
        require(
            digest(choices) == digest(inputs["choices"])
            and len(packs) == len(inputs["packs"])
            and all(
                all(ref[key] == v for key, v in p.items())
                for p, ref in zip(packs, inputs["packs"], strict=True)
            ),
            "changed transactions",
        )
    results = {}
    jobs = individual()
    for name, folder in branches.items():
        print(name, len(jobs), folder.name, flush=True)
        results[name] = execute(work, folder, jobs, workers)
    for j, p in enumerate(inputs["packs"]):
        if existing:
            clone(existing / "panel", work, p["native"])
            parent = clone(existing / "panel", work, p["edition"])
        else:
            parent = work / p["edition"]
        folder = edition.scenario(work, parent, p["edition"])
        requests = group(p["candidates"])
        print(j + 1, len(requests), folder.name, flush=True)
        results[p["edition"]] = execute(work, folder, requests, workers)
    write(
        work / "completed.json",
        encode(
            {
                "source": digest(historical),
                "versions": results,
                "card": edition.check_inputs(),
                "rankEligible": False,
            }
        ),
    )
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--cards", type=Path, help="full profile directory with 10/cards.jsonl"
    )
    source.add_argument(
        "--existing",
        type=Path,
        help="parent folder containing the two course subdirectories day and panel",
    )
    a = p.parse_args()
    run(a.work.resolve(), a.workers, a.existing, a.cards)
