"""Predeclared paired choices under the native 1E/2D/3D/4B clocks. No rating writes."""

from __future__ import annotations

import argparse
import gzip
import json
import multiprocessing
import shutil
import subprocess
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as F
from pathlib import Path

from . import cove_trials as cove, mission_plan as plan, mission_replay as replay
from .field_profiles import _pin, physical_set, require
from .live_pilot import ROOT, HERE, sha, tree, write
from .validation import digest, encode, verify_bundle

FIRST = (622391, 737311)
SIZE = 32
DAYS = ("1E", "2D", "3D", "4B")
# These interventions keep the native authority, character and cost rules.
WRAPPERS = {
    "1E": ("mountain_return_policy.mjs", "decision_mountain.mjs"),
    "3D": ("breach_policy.mjs", "decision_breach.mjs"),
}


def experiments(day):
    """Each group is a pair or a set of alternatives in the same situation."""
    if day == "1E":
        return {
            "entry": {
                key: {**plan.mountain()["card"], "pace": pace}
                for key, pace in (("hurry", "fast"), ("ordinary", "ordinary"), ("react", "fast"))
            }
        }
    if day == "3D":
        return {
            k: {
                choice: {"world": world, "policy": "without-screen" if choice == "none" else "protected-trip"}
                for choice in ("direct", "react", "bard", "none")
            }
            for k, world in (("usual", {}), ("persistent", {"persistentThreat": True}))
        }
    if day == "4B":
        return {
            k: {
                who: {
                    **plan.parley()["reneged"],
                    "visitor": visitor,
                    "world": {**plan.parley()["reneged"]["world"], "brief": brief, "release": promise},
                }
                for who, visitor in (("promise", None), ("wizard", "Wizard"), ("tools", "Rogue"))
            }
            for k, brief, promise in (
                ("lock", "lock", "renege"),
                ("exchange", "exchange", "renege"),
                ("honour", "lock", "honor"),
            )
        }
    require(day == "2D", "unknown day")
    # Everyone starts with the same advance precaution against locks.
    # The primer and book vary only BETWEEN groups. No hidden landing status
    # informs the policy. Both configurations literally pay for the same rest.
    return {
        k: {
            f"{study}-{caster}": {
                "world": {
                    "field": {"opening": "locks", "book": book, "study": study},
                    "survey": survey,
                    "landing": landing,
                },
                "itinerary": {"rest": True, "scouting": "none", "explore": False, "caster": caster},
            }
            for study in ("keep", "survey")
            for caster in ("wizard", "available")
        }
        for k, book, survey, landing in (
            ("known", "carried", True, "clear"),
            ("absent", "lodging", True, "clear"),
            ("no-map", "carried", False, "clear"),
            ("blocked", "carried", True, "rockfall"),
        )
    }


def setup(day, base, output):
    address = cove.ADDRESS if day == "2D" else replay.manifest(day)["edition"]
    source = base / address
    verify_bundle(source, address)
    if day == "2D":
        verify_bundle(base / cove.NATIVE, cove.NATIVE)
    if day not in WRAPPERS:
        return {"base": source}
    label, wrapper = WRAPPERS[day]
    result = {"base": source, "react": child(source, output, label, wrapper)}
    if day == "3D":
        result["bard"] = child(source, output, label, "decision_guard.mjs")
    return result


def child(source, output, label, wrapper):
    tmp = output / "new"
    shutil.copytree(source, tmp, ignore=shutil.ignore_patterns("manifest.json"))
    policy = tmp / "adventure" / label
    require(policy.read_bytes() == (HERE / label).read_bytes(), "changed policy")
    policy.rename(tmp / "adventure/initial_policy.mjs")
    shutil.copyfile(HERE / wrapper, policy)
    manifest = encode(tree(tmp))
    write(tmp / "manifest.json", manifest)
    target = output / sha(manifest)
    tmp.rename(target)
    verify_bundle(target, target.name)
    return target


def protection(row, verdict, origin):
    """Two counterfactuals from the very same clock. Never feed them to the controller."""
    details = verdict["proof"]
    strikes = [
        e["information"][0]
        for e in row["audit"]
        if e["type"] == "completion" and e["adapterId"] == "swipe" and origin <= e["at"] < origin + 36
    ]
    opened = verdict["parts"]["opener"]
    require(verdict["value"] is not None and type(opened) is bool, "unresolved opener")
    other = F(verdict["value"]) - F(11, 40) * opened
    protected = len(details["finalGuards"]) == 3
    interrupted = len(details["interruptions"])
    return dict(
        openedAt=details["openingSeconds"],
        protectedBy=[s["actor"] for s in details["protection"]],
        interrupted=interrupted,
        injury=details["openerDamage"],
        fullyProtected=protected,
        firstTarget=strikes[0]["target"] if strikes else None,
        firstHit=strikes[0]["hit"] if strikes else None,
        protectedValue=str(other + F(11, 40) * protected),
        uninterruptedValue=str(other + F(11, 40) * bool(opened and not interrupted)),
    )


def batch(day, group, seed, bundles, output):
    options = experiments(day)[group]
    answers = []
    raw = []
    for selected, option in options.items():
        folder = bundles.get(selected, bundles["base"])
        if day == "1E":
            request = dict(option, seed=seed)
        else:
            request = {**option, "world": dict(option["world"], seed=seed)}
        if day == "2D":
            request["label"] = selected
            data = execute([cove.NODE, folder, encode([request]).decode()])
            require(len(data) == 1, "expected one itinerary")
            verdict = cove.check(request, data[0])
            verdict["rankEligible"] = False
            verdict["payments"] = [p[2:] for p in data[0]["proof"]["payments"]]
            verdict["before"] = digest([data[0]["proof"][k] for k in ("saved", "rest")])
            require(verdict.pop("seed") == seed, "changed seed")
            (trace,) = execute([HERE / "decision_cove.mjs", folder, encode(request).decode()])
            require(
                trace["vane"] == verdict["vane"]
                and trace["person"] == verdict["caster"]
                and trace["casts"] == sum(p[1] == "Dimension Door" for p in verdict["payments"]),
                "inconsistent second traversal",
            )
            verdict["approach"] = digest(trace["prefix"])
        else:
            if day == "1E":
                data = execute([plan.PROGRAMS[day], folder], [request])
                require(len(data) == 1 and data[0]["world"] == request, "wrong mountain conditions")
                verdict = replay.adjudicator.mountain(data[0])
                # Fixed-roster terminal sensitivity only, with no resurrection
                # or outside intervention. Retain all other unresolved states.
                dead = verdict["proof"]["throughStop"]["deaths"]
                # A death cannot undo a previous arrival. Even an unverified
                # entry keeps its possible half. Only withdrawal is excluded.
                verdict["terminalUpper"] = verdict["upper"] if not dead else "1/2"
            else:
                request.update(id=selected)
                data = execute([plan.PROGRAMS[day], day, folder], dict(day=day, cases=[request]))
                require(
                    len(data) == 2 and data[0]["case"] == request and data[1]["contract"]["id"] == day,
                    "wrong conditions",
                )
                verdict = replay.adjudicator.encounter(day, data[0])
                if day == "4B":
                    before = data[0]["times"]["second"] + 300
                    verdict["before"] = digest([c for c in data[0]["calls"] if c["at"] < before])
                else:
                    before = data[0]["header"]["times"]["ritual-origin"]
                    verdict["before"] = digest([c for c in data[0]["calls"] if c["at"] < before])
                    verdict.update(protection(data[0], verdict, before))
                    verdict["screens"] = [
                        c["at"] - before
                        for c in data[0]["calls"]
                        if c["action"]["adapterId"] == "screen" and "receipt" in c
                    ]
        if day == "3D" and selected == "bard":
            require(set(verdict["protectedBy"]) == {"Bard"}, "wrong guard")
        raw.append(data[0])
        answers.append(dict(day=day, group=group, choice=selected, seed=seed, edition=folder.name, **verdict))
    require(len({r.get("before") for r in answers}) == 1, "different prefix")
    write(output / f"{group}-{seed}.json.gz", gzip.compress(encode(raw), compresslevel=1, mtime=0))
    return answers


def execute(argv, request=None):
    raw = subprocess.check_output(
        ["node", "--v8-pool-size=1", *argv],
        cwd=ROOT,
        timeout=240,
        input=None if request is None else encode(request),
    )
    return [json.loads(line) for line in raw.splitlines()]


def effects(pairs):
    """Bounds for the paired difference, including every unobserved component."""
    require(pairs and all(a["seed"] == b["seed"] for a, b in pairs), "unmatched seeds")
    lo, hi = F(0), F(0)
    for a, b in pairs:
        for r in (a, b):
            require(0 <= F(r["lower"]) <= F(r["upper"]) <= 1, "invalid result bounds")
        lo += F(b["lower"]) - F(a["upper"])
        hi += F(b["upper"]) - F(a["lower"])
    return [str(lo / len(pairs)), str(hi / len(pairs))]


def summarize(day, rows, seeds):
    index = {(r["group"], r["choice"], r["seed"]): r for r in rows}
    require(
        len(index) == len(rows) == sum(map(len, experiments(day).values())) * len(seeds),
        "missing or duplicated case",
    )
    if day == "2D":
        for seed in seeds:
            for p in experiments(day)["known"]:
                require(
                    index["known", p, seed]["approach"] == index["blocked", p, seed]["approach"],
                    "hidden landing affected an earlier choice",
                )
    if day == "4B":
        for seed in seeds:
            for choice in experiments(day)["lock"]:
                require(
                    index["lock", choice, seed]["before"] == index["honour", choice, seed]["before"],
                    "undisclosed breach of promise affected early decisions",
                )
    report = {}
    for group, opts in experiments(day).items():
        first = next(iter(opts))
        baseline = [index[group, first, seed] for seed in seeds]
        for opt in opts:
            sample = [index[group, opt, seed] for seed in seeds]
            result = dict(
                n=len(seeds),
                mean=[str(sum(F(r[k]) for r in sample) / len(seeds)) for k in ("lower", "upper")],
                fromFirst=effects(list(zip(baseline, sample, strict=True))) if first != opt else None,
            )
            if day == "2D":
                result.update(
                    {
                        k: Counter(str(r[k]) for r in sample)
                        for k in ("caster", "vane", "swap", "rescued", "gap")
                    }
                )
                result["paidSlots"] = Counter(
                    f"{who}/{name}/{rank}" for r in sample for who, name, rank in r["payments"]
                )
            else:
                result["parts"] = {
                    part: Counter(str(r["parts"][part]) for r in sample) for part in plan.WEIGHTS[day]
                }
            if day == "3D":
                result.update(
                    interruptions=Counter(str(r["interrupted"]) for r in sample),
                    openingTime=Counter(str(r["openedAt"]) for r in sample),
                    legacyFirst=Counter(
                        f"{r['firstTarget']}/{r['firstHit']}/{r['fullyProtected']}" for r in sample
                    ),
                    first=Counter(
                        f"{r['firstTarget']}/{r['firstHit']}/{r['parts']['opener']}" for r in sample
                    ),
                    intercepted=Counter(p for r in sample for p in r["protectedBy"]),
                    injuryTotal=sum(r["injury"] for r in sample),
                    alternatives={
                        k: str(sum(F(r[k]) for r in sample) / len(sample))
                        for k in ("protectedValue", "uninterruptedValue")
                    },
                )
            if day == "1E":
                result["closedRosterUpper"] = str(sum(F(r["terminalUpper"]) for r in sample) / len(sample))
                result["withDeaths"] = sum(bool(r["proof"]["throughStop"]["deaths"]) for r in sample)
            report[group + "/" + opt] = result
    return report


def build(day, base, out, workers, *, probe=False):
    require(
        day in DAYS and not out.exists() and not out.is_relative_to(ROOT), "need a new external directory"
    )
    out.mkdir(parents=True)
    bundles = setup(day, base, out)
    seeds = [s + i for s in FIRST for i in ([0] if probe else range(1, SIZE + 1))]
    files = (
        [Path(__file__), Path(cove.__file__), cove.NODE, HERE / "decision_cove.mjs"]
        if day == "2D"
        else [Path(__file__), Path(replay.__file__)]
    )
    files.extend(HERE / w for d, (_, w) in WRAPPERS.items() if d == day)
    if day == "3D":
        files.append(HERE / "decision_guard.mjs")
    config = dict(
        day=day,
        bundles={k: f.name for k, f in bundles.items()},
        program={p.name: sha(p.read_bytes()) for p in files},
        parent=cove.plan() if day == "2D" else replay.manifest(day),
        conditions=experiments(day),
        seeds=seeds,
        probe=probe,
        rankEligible=False,
    )
    write(out / "plan.json", encode(config))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        tasks = [pool.submit(batch, day, g, seed, bundles, out) for seed in seeds for g in experiments(day)]
        rows = [row for task in tasks for row in task.result()]
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    if day == "2D":
        verify_bundle(base / cove.NATIVE, cove.NATIVE)
    write(out / "verdicts.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    data = dict(
        plan=config,
        observations=digest(rows),
        n=len(rows),
        groups=summarize(day, rows, seeds),
        batches=[
            summarize(day, [r for r in rows if r["seed"] in selected], selected)
            for selected in [seeds[: len(seeds) // 2], seeds[len(seeds) // 2 :]]
        ],
    )
    write(out / "report.json", encode(data))
    print(day, len(rows), digest(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--day", choices=DAYS, required=True)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--probe", action="store_true")
    args = p.parse_args()
    build(args.day, args.base.resolve(), args.out.resolve(), args.workers, probe=args.probe)
