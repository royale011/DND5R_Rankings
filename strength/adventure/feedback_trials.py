"""Recheck 2D after actor-visible failures. Keep the original party and full clock."""

import argparse
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from . import (
    decision_days as runtime,
    respite_trials as original,
    feedback_edition as edition,
)
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, digest, verify_bundle

FIRST = (1835443, 1983371)
COUNT = 16
DRIVERS = (
    "feedback_edition.py",
    "feedback_checks.mjs",
    "respite_feedback.mjs",
    "feedback_trials.py",
)


def options(seed):
    (wizard,) = [a for a in original.cases(seed) if a["label"] == "warned"]
    (gate,) = [a for a in original.cases(seed) if a["label"] == "reserve-wizard"]

    def case(name, template, *, info="known", policy="known", limit=32, **changes):
        team = template == gate
        who = "warlock" if team else "rogue"
        return dict(
            label=name,
            world=dict(template["world"], kit=who, personal=info, **changes),
            policy=dict(
                template["policy"],
                lead=who,
                feedbackStyle=policy,
                observationLimit=limit,
            ),
        )

    return [
        case("arcane-once", wizard, policy="once"),
        case("arcane-known", wizard),
        case("arcane-quiet", wizard, info="concealed"),
        case("arcane-limit", wizard, limit=1),
        case("kit-once", gate, policy="once"),
        case("kit-known", gate),
        case("kit-quiet", gate, info="concealed"),
        case("kit-limit", gate, limit=1),
        case("kit-exposed", gate, sideDoor="exposed"),
        case("kit-twice", gate, limit=2),
        case("kit-eight", gate, limit=8),
        case("kit-sixteen", gate, limit=16),
    ]


def verify(rows, seeds, maker):
    require(
        [(r["seed"], r["label"]) for r in rows]
        == [(n, c["label"]) for n in seeds for c in maker(n)],
        "paired full-day coverage",
    )
    grouped = {c["label"]: [] for c in maker(0)}
    for r in rows:
        grouped[r["label"]].append(r)
        require(
            not r["rankEligible"] and not (r["stopped"] and r["vane"] is not None),
            "false terminal claim",
        )
        if r["firstGem"] is not None:
            require(r["firstGem"] < r["at"], "late retrieval")
    return grouped


def tally(sample):
    first = [r for r in sample if r["firstGem"] is not None]
    return dict(
        n=len(sample),
        first=len(first),
        resolved=sum(r["vane"] is not None for r in sample),
        installed=sum(r["vane"] is True for r in sample),
        contact=sum(r["contact"] for r in sample),
        spending=sum(s[1] == "Knock" for r in sample for s in r["spells"]),
        limited=sum(r["stopped"] for r in sample),
        hide=sum(
            c[3] == "hide" and c[2] == "cove" for r in sample for c in r["checks"]
        ),
        picks=sum(
            c[3] in ("pick-passage", "unlock") for r in sample for c in r["checks"]
        ),
    )


def summarize(batch, extra, prior):
    oldseeds = [n + i for n in original.FIRST for i in range(original.SIZE)]
    common = verify(batch, oldseeds, original.cases)
    rerun = original.aggregate(batch, oldseeds)
    require(len(prior) == len(batch), "missing old receipts")
    drift = Counter()
    for old, new in zip(prior, batch, strict=True):
        require(
            all(
                new[k] == old[k]
                for k in (
                    "seed",
                    "label",
                    "arrived",
                    "saved",
                    "lost",
                    "brief",
                    "stocks",
                )
                if k != "stocks" or new["label"] == "screened"
            ),
            "changed fire conditions",
        )
        for field in (
            "vane",
            "installed",
            "contact",
            "spells",
            "stocks",
            "report",
            "rest",
            "book",
        ):
            if old[field] != new[field]:
                drift[new["label"] + "/" + field] += 1
    seeds = [a + i for a in FIRST for i in range(COUNT)]
    unknown = verify(extra, seeds, options)
    for label, group in unknown.items():
        control = unknown[label.split("-")[0] + "-known"]
        for a, b in zip(group, control, strict=True):
            require(
                a["approach"] == b["approach"] and a["approach"] is not None,
                "changed first declaration",
            )
    # Increasing the observation budget cannot remove a completed outcome.
    for label in ("kit-limit", "kit-twice", "kit-eight", "kit-sixteen"):
        for a, b in zip(unknown[label], unknown["kit-known"], strict=True):
            require(
                a["checks"] == b["checks"][: len(a["checks"])], "future budget leaked"
            )
            if not a["stopped"]:
                require(a["witness"] == b["witness"], "changed closed trace")

    def stats(v):
        i = len(v) // 2
        return dict(total=tally(v), batches=[tally(v[:i]), tally(v[i:])])

    return dict(
        original=rerun,
        changes=drift,
        main={k: stats(v) for k, v in common.items()},
        additional={k: stats(v) for k, v in unknown.items()},
    )


def schedule():
    groups = [(original.cases, original.FIRST, original.SIZE), (options, FIRST, COUNT)]
    return [
        f(a + i)[j : j + 4]
        for f, starts, size in groups
        for a in starts
        for i in range(size)
        for j in range(0, len(f(0)), 4)
    ]


def one(folder, inputs):
    return runtime.execute([folder / "verify.mjs", folder, encode(inputs).decode()])


def run(work, base, workers):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "fresh external work required",
    )
    cpus = physical_set(workers)
    folder = edition.build(work, base)
    jobs = schedule()
    source = ROOT / "docs/work-notes/adventure-policy-evidence/horizon-20261213"
    previous = [
        json.loads(x) for x in (source / "respite.jsonl").read_bytes().splitlines()
    ]
    require(
        json.loads((source / "respite.json").read_bytes())["observations"]
        == digest(previous),
        "old record changed",
    )
    plan = dict(
        edition=folder.name,
        parent=edition.PARENT,
        program={k: sha((HERE / k).read_bytes()) for k in DRIVERS},
        jobs=digest(jobs),
        rankEligible=False,
        prior=digest(previous),
        first=FIRST,
        count=COUNT,
        examples=options(0),
    )
    write(work / "plan.json", encode(plan))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(cpus,),
    ) as pool:
        tasks = {pool.submit(one, folder, j): i for i, j in enumerate(jobs)}
        for job in as_completed(tasks):
            write(work / f"runs/{tasks[job]}.json", encode(job.result()))
    result = [
        r
        for i in range(len(jobs))
        for r in json.loads((work / f"runs/{i}.json").read_bytes())
    ]
    verify_bundle(folder, folder.name)
    verify_bundle(
        work / edition.current.parent.cove.NATIVE, edition.current.parent.cove.NATIVE
    )
    require(
        all(sha((HERE / n).read_bytes()) == v for n, v in plan["program"].items()),
        "program changed during run",
    )
    split = len(previous)
    totals = summarize(result[:split], result[split:], previous)
    write(work / "feedback.jsonl", b"".join(encode(r) + b"\n" for r in result))
    write(
        work / "feedback.json",
        encode(dict(plan=plan, observations=digest(result), **totals)),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work, a.base, a.workers)
