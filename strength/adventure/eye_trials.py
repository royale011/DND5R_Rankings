"""One fixed party on a bounded 2D reconnaissance branch, no unconditional campaign result."""

import argparse
from collections import Counter
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import cove_eye_edition as eye, cove_trials as cove, decision_days as days
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

DRIVER = HERE / "eye_run.mjs"
FIRST = (626301, 748501)
COUNT = 16


def cases(seed):
    def option(
        label, corridor="screened", study="eye", book="carried", rest=True, share=True, landing="clear"
    ):
        return dict(
            label=label,
            rest=rest,
            shareRoute=share,
            world=dict(
                seed=seed,
                corridor=corridor,
                field=dict(book=book, study=study),
                survey=False,
                landing=landing,
            ),
        )

    return [
        option("unmeasured", "unmeasured"),
        option("screened"),
        option("exposed", "exposed"),
        option("blocked", "blocked"),
        option("rockfall", landing="rockfall"),
        option("no-book", book="lodging"),
        option("no-rest", rest=False),
        option("no-report", share=False),
        option("unchanged", study="keep"),
    ]


def check(seed, rows):
    require(
        [(r["seed"], r["label"]) for r in rows] == [(seed, c["label"]) for c in cases(seed)], "changed cases"
    )
    d = {r["label"]: r for r in rows}
    for prefix, other in [
        ("untilBarrier", "blocked"),
        ("untilThreat", "exposed"),
        ("untilThreat", "unmeasured"),
        ("untilLanding", "rockfall"),
    ]:
        require(d["screened"][prefix] == d[other][prefix], "hidden geometry changed an earlier choice")
    for label, r in d.items():
        require(r["rankEligible"] is False and r["unresolved"] == (r["vane"] is None), "wrong gap status")
        require(
            r["attempted"] == bool(r["spent"]) and r["visualized"] == (r["sensor"] == "visualized"),
            "unaudited use",
        )
        if label in ("unchanged", "no-rest", "no-book", "no-report"):
            require(not r["attempted"] and not r["heard"] and not r["vane"], "unearned scouting")
            if label != "no-report":
                require(not r["changed"], "unearned preparation")
        if r["attempted"]:
            require(r["changed"] and r["heard"] and r["spent"][0][1:] == ["Arcane Eye", 4], "no paid eye")
            status, n = {
                "screened": ("visualized", 8),
                "rockfall": ("observed-blockage", 8),
                "exposed": ("in-blindsight", 7),
                "blocked": ("solid-barrier", 5),
                "unmeasured": ("unknown-cover", 7),
            }[label]
            require(r["sensor"] == status and len(r["steps"]) == n, "wrong sight endpoint")
            require(
                all(b["at"] >= a["at"] + 6 for a, b in zip(r["steps"], r["steps"][1:])), "extra eye movement"
            )
            if label in ("exposed", "unmeasured"):
                require(r["unresolved"], "unresolved encounter treated as failure")
        require(
            r["physical"] == all(len(r["receiptsByItem"][k]) == 1 for k in ("B6-gem", "B13-gem"))
            and r["unresolved"] == bool(r["gaps"])
            and (r["unresolved"] or r["physical"] == r["vane"]),
            "inconsistent completed installation",
        )
        if r["physical"]:
            require(
                label == "screened"
                and r["first"]
                and r["visualized"]
                and r["travel"] == 2
                and [x[1:] for x in r["spent"]]
                == [["Arcane Eye", 4], ["Dimension Door", 4], ["Dimension Door", 4]],
                "unpaid delivery",
            )
    return d


def run_one(folder, seed):
    rows = days.execute([DRIVER, folder, encode(cases(seed)).decode()])
    check(seed, rows)
    return rows


def summary(rows):
    def group(items):
        return dict(
            n=len(items),
            **{
                k: sum(r[k] for r in items)
                for k in ("changed", "heard", "attempted", "visualized", "first", "travel")
            },
            spent=sum(len(r["spent"]) for r in items),
            sensor=Counter(str(r["sensor"]) for r in items),
            witnessedBoth=sum(r["physical"] for r in items),
            rescued=Counter(str(r["rescueCount"]) for r in items),
            dayVane=Counter(str(r["vane"]) for r in items),
        )

    labels = [c["label"] for c in cases(0)]
    require(len(rows) == len(labels) * COUNT * len(FIRST), "incomplete batch")
    streams = [rows[i : i + len(labels)] for i in range(0, len(rows), len(labels))]
    tests = [
        check(seed, stream)
        for seed, stream in zip((a + i for a in FIRST for i in range(COUNT)), streams, strict=True)
    ]
    return {
        k: dict(
            **group([r[k] for r in tests]),
            batches=[group([r[k] for r in batch]) for batch in (tests[:COUNT], tests[COUNT:])],
        )
        for k in labels
    }


def run(work, base, workers):
    work = work.resolve()
    require(not work.exists() and not work.is_relative_to(ROOT), "new external workspace required")
    folder = eye.build(work, base)
    seeds = [a + i for a in FIRST for i in range(COUNT)]
    config = dict(
        edition=folder.name,
        parent=cove.ADDRESS,
        native=cove.NATIVE,
        rankEligible=False,
        conditions=cases(0),
        program={
            p.name: sha(p.read_bytes())
            for p in (DRIVER, Path(__file__), Path(eye.__file__), HERE / "cove_eye.mjs")
        },
        rules=eye.sources(),
        first=FIRST,
        size=COUNT,
    )
    write(work / "plan.json", encode(config))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        jobs = [pool.submit(run_one, folder, seed) for seed in seeds]
        rows = [r for job in jobs for r in job.result()]
    verify_bundle(folder, folder.name)
    verify_bundle(work / cove.NATIVE, cove.NATIVE)
    data = dict(plan=config, observations=digest(rows), results=summary(rows))
    write(work / "eye.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(work / "eye.json", encode(data))
    print(folder.name, len(rows), digest(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    run(args.work, args.base, args.workers)
