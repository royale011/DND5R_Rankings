"""Independent replications of the Mountain Door tradeoff. No score penalty."""

import argparse
import json
import multiprocessing
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from fractions import Fraction as F
from pathlib import Path

from . import decision_days as days, mountain_entry, mission_outcomes
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .marginal import contrast
from . import mountain_positions as movement
from .validation import digest, encode, verify_bundle

REFERENCE = ROOT / "docs/work-notes/adventure-policy-evidence/entrance-20261213"
FIRST = (2255021, 2467223)
SIZE = 256
OPTIONS = ("ordinary", "react", "hurry")


def cases(start):
    return [n + i for n in start for i in range(SIZE)]


def observe(script, folder, choice, inputs):
    jobs = [dict(days.experiments("1E")["entry"][choice], seed=n) for n in inputs]
    witness = days.execute([script, folder], jobs)
    readings = []
    for job, row in zip(jobs, witness, strict=True):
        require(row["world"] == job, "changed encounter")
        verdict = mission_outcomes.mountain(row)
        parts = verdict["parts"]
        result = verdict["proof"]["throughStop"]
        require(
            mountain_entry.front(row)["entrance"] == parts["entrance"],
            "inconsistent admission",
        )
        actors = row["end"]["actors"]
        dead = [a["id"] for a in actors if a["dead"]]
        require(
            result["deaths"] == dead
            and len(actors) == 4
            and len(set(dead)) == len(dead),
            "invalid roster",
        )
        if parts["withdrawal"] is True:
            require(parts["entrance"] is True and not dead, "false escape")
        readings.append(
            dict(
                choice=choice,
                seed=job["seed"],
                parts=parts,
                dead=dead,
                lower=verdict["lower"],
                upper=verdict["upper"],
                closedAt=row["end"]["through"],
                boundary=[
                    (t["at"], t["mover"], t["from"], t["to"])
                    for t in row["moves"]
                    if t["at"] == 38
                ]
                if job["seed"] == 2467228
                else [],
                end=row["end"]["at"],
                stop=row["end"]["stop"],
                hp=[a["hp"] for a in actors],
                witness=digest(row),
            )
        )
    return readings


def report(rows, seeds):
    require(
        len(seeds) == len(set(seeds)) and len(seeds) > 0 and len(seeds) % 2 == 0,
        "invalid batches",
    )
    require(
        [(r["choice"], r["seed"]) for r in rows]
        == [(c, n) for c in OPTIONS for n in seeds],
        "mismatched trials",
    )

    def stats(values):
        counts = Counter()
        for r in values:
            losses = len(r["dead"])
            p = r["parts"]
            require(not losses or p["withdrawal"] is not True, "dead actor escaped")
            require(
                F(r["lower"]) == F(sum(x is True for x in p.values()), 2)
                and F(r["upper"]) == F(sum(x is not False for x in p.values()), 2),
                "false certainty",
            )
            counts.update(
                n=1,
                entered=p["entrance"] is True,
                escaped=p["withdrawal"] is True,
                open=r["lower"] != r["upper"],
                oneOrMore=losses > 0,
                dead=losses,
                lostAll=losses == 4,
                allDown=all(h <= 0 for h in r["hp"]),
                partialAfterDeath=losses > 0 and p["entrance"] is True,
            )
        return dict(**counts)

    types = {c: [r for r in rows if r["choice"] == c] for c in OPTIONS}
    half = len(seeds) // 2
    out = {
        c: dict(total=stats(v), batches=[stats(v[:half]), stats(v[half:])])
        for c, v in types.items()
    }
    pairs = {}
    for c in OPTIONS[1:]:
        left, right = types["ordinary"], types[c]
        intervals = contrast(
            *[
                [(r["seed"], F(r["lower"]), F(r["upper"])) for r in values]
                for values in (left, right)
            ]
        )
        data = Counter()
        for x, y in zip(left, right, strict=True):
            data.update(
                newDeath=not x["dead"] and bool(y["dead"]),
                avoidedDeath=bool(x["dead"]) and not y["dead"],
                more=len(x["dead"]) < len(y["dead"]),
                fewer=len(x["dead"]) > len(y["dead"]),
                bothEntered=x["parts"]["entrance"] is True
                and y["parts"]["entrance"] is True,
                bothEscaped=x["parts"]["withdrawal"] is True
                and y["parts"]["withdrawal"] is True,
            )
        pairs[c] = dict(
            paired=data,
            difference={k: str(v) if type(v) is F else v for k, v in intervals.items()},
        )
    return dict(conditions=out, versusOrdinary=pairs)


def run(base, work, workers):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "new scratch directory required",
    )
    parent = json.loads((REFERENCE / "feedback.json").read_bytes())
    script = base / "regroup.mjs"
    require(sha(script.read_bytes()) == parent["referee"], "unreviewed judgement")
    children = {
        tag: movement.revise(base / key, work, key)
        for tag, key in parent["editions"].items()
        if tag.endswith("/wait")
    }
    paths = {
        k: children[("react" if k == "react" else "clear") + "/wait"] for k in OPTIONS
    }
    seeds = cases(FIRST)
    controls = {k: days.experiments("1E")["entry"][k] for k in OPTIONS}
    plan = dict(
        parent=digest(parent),
        editions={k: v.name for k, v in paths.items()},
        controls=controls,
        seeds=seeds,
        code={
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(mountain_entry.__file__),
                Path(movement.__file__),
                movement.MODULE,
                Path(mission_outcomes.__file__),
                HERE / "marginal.py",
            )
        },
        rankEligible=False,
    )
    write(work / "plan.json", encode(plan))
    groups = [(k, seeds[i : i + 4]) for k in OPTIONS for i in range(0, len(seeds), 4)]
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(physical_set(workers),),
    ) as pool:
        pending = {
            pool.submit(observe, script, paths[k], k, inputs): i
            for i, (k, inputs) in enumerate(groups)
        }
        for job in as_completed(pending):
            write(work / f"runs/{pending[job]}.json", encode(job.result()))
    rows = [
        r
        for i in range(len(groups))
        for r in json.loads((work / f"runs/{i}.json").read_bytes())
    ]
    for path in paths.values():
        verify_bundle(path, path.name)
    require(
        all(sha((HERE / k).read_bytes()) == v for k, v in plan["code"].items())
        and sha(script.read_bytes()) == parent["referee"],
        "runtime changed",
    )
    results = report(rows, seeds)
    write(work / "retreat.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(
        work / "retreat.json",
        encode(dict(plan=plan, measurements=digest(rows), **results)),
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("base", type=Path)
    a.add_argument("work", type=Path)
    a.add_argument("--workers", type=int, default=1)
    args = a.parse_args()
    run(args.base, args.work, args.workers)
