"""One withheld position. Keep the party, spells, geometry and commitments fixed."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grid_policy as grid
from . import treasury_delivery as study
from . import treasury_transport as io
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = study.PUBLIC.with_name("treasury-boundary-20261215")
OLD = [80, 55, 40]
NEW = [85, 55, 40]


def paired():
    source = study.PUBLIC
    results = iter(
        map(json.loads, (source / "deliveries.jsonl").read_bytes().splitlines())
    )
    head = json.loads((source / "inputs.json").read_bytes())
    for (m, _, jobs), (g, engine, _) in zip(
        study.run.schedule(), head["headers"], strict=True
    ):
        require(m == g, "wrong grid")
        arms = []
        for key, q, b in jobs:
            mode, arm, seed, h, v = next(results)
            require((mode, arm, seed) == (m, key, b["seed"]), "wrong endpoint")
            if key != "back":
                continue
            new = deepcopy(q)
            p = new["world"]["situation"]["ledge"]
            require(p == OLD, "not the selected perch")
            p[0] += 5
            arms.append((new, b, study.check.prefix(b, q, h, v)))
        yield m, engine, arms
    require(next(results, None) is None, "extra arm")


def generate(src, dest, workers):
    require(not dest.exists() and not dest.is_relative_to(ROOT), "new work location")
    dest.mkdir(parents=True)
    for m, engine, arms in paired():
        verify_bundle(src / engine, engine)
        jobs = [q for q, _, _ in arms]
        rows = io.jobs(src / engine, jobs, workers)
        verify_bundle(src / engine, engine)
        write(dest / (m + ".json"), encode([digest(jobs), digest(rows), rows]))


def read(work):
    index = {}
    series = []
    for m, engine, arms in paired():
        a, b, rows = json.loads((work / (m + ".json")).read_bytes())
        index[m] = [engine, a, b]
        for (q, prior, old), r in zip(arms, rows, strict=True):
            require(
                r
                == {
                    **old,
                    "last": r["last"],
                    "initial": {**old["initial"], "prior": r["initial"]["prior"]},
                },
                "changed approach",
            )
            series.append([m, prior["seed"], r["initial"]["prior"], r["last"]])
    return index, series


def compare(m, old, new, q):
    was = old["last"]
    now = new["last"]
    dist = study.check.range_to
    path = study.check.WALK
    a = [dist(m, OLD, p) for p in path]
    b = [dist(m, NEW, p) for p in path]
    grid.consistent(min(a) > 60 and min(b[:-1]) > 60, "preceding cell is exposed")
    require(
        q["world"]["situation"]["ledge"] == NEW and q["policy"]["retrieval"] == "walk",
        "changed tactic",
    )
    crossed = False
    if new["next"]["departure"]["heard"]:
        require(
            was["stage"] == now["stage"] == "shore-alert" and not now["completed"],
            "ignored pending alarm",
        )
    else:
        require(was["stage"] == "installed", "paired control did not deliver")
        if b[-1] <= 60:
            first = next(e for e in now["observed"] if e[4])
            grid.consistent(
                first[1:5] == ["rogue", "B13-hoard", None, True]
                and first[5][0][2] == 60
                and "blindsight" in first[5][0][3],
                "not detected on approach",
            )
            require(
                now["stage"] == "guide-contact"
                and now["completed"] == was["completed"][:5]
                and now["strides"] == was["strides"][:3]
                and now["places"][5] == ["B13-gem", "B13-hoard", None]
                and not now["returnTrip"]
                and not now["debit"]
                and now["reach"]["specimen"] == was["reach"]["specimen"]
                and now["reach"]["discovery"] == was["reach"]["discovery"]
                and now["party"] == was["party"]
                and now["at"] == first[0],
                "changed choices or unearned loot",
            )
            crossed = True
        else:
            study.check.adjudicate(m, "edge", q, new)
            require({**now, "observed": was["observed"]} == was, "unexplained change")
    return {
        "grid": m,
        "seed": old["seed"],
        "beforeFeet": a[-1],
        "afterFeet": b[-1],
        "firstDifferenceAtPickup": int(crossed),
        "earlier": was["stage"],
        "later": now["stage"],
        "oldProof": digest(old),
        "newProof": digest(new),
    }


def render(index, items):
    records = iter(items)
    batches = {m: {} for m in grid.MODES}
    for m, engine, arms in paired():
        answers = []
        for q, base, old in arms:
            g, seed, tag, row = next(records)
            require(
                (g, seed) == (m, old["seed"]) and seed not in batches[m], "missing pair"
            )
            r = study.check.prefix(base, q, tag, row)
            answers.append(r)
            batches[m][seed] = (old, r, q)
        require(
            index[m] == [engine, digest([q for q, _, _ in arms]), digest(answers)],
            "changed continuation",
        )
    require(
        next(records, None) is None and set(index) == set(grid.MODES), "extra result"
    )
    # A route may not reach this point on the other ruler. Use the full
    # union, without filling in an outcome for a missing conditional event.
    union = set().union(*batches.values())
    detail = {m: [] for m in grid.MODES}

    def audit(m, key, data):
        if data is not None:
            detail[m].append(compare(m, *data))

    chosen = grid.choose(
        {m: {k: grp.get(k) for k in sorted(union)} for m, grp in batches.items()}, audit
    )
    rows = [r for m in grid.MODES if m not in chosen["quarantined"] for r in detail[m]]
    files = {
        "inputs.json": encode(index),
        "outcomes.jsonl": b"".join(encode(row) + b"\n" for row in items),
        "pairs.csv": csv(rows),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": chosen,
            "runs": len(rows),
            "scope": "one-square",
            "earlier": sha((study.PUBLIC / "summary.json").read_bytes()),
            "audit": sha((HERE / "treasury_boundary.py").read_bytes()),
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    data = render(
        json.loads((path / "inputs.json").read_bytes()),
        list(map(json.loads, (path / "outcomes.jsonl").read_bytes().splitlines())),
    )
    require(
        set(data) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in data.items()),
        "changed result",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run", nargs=2, type=Path)
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    if a.run:
        generate(a.run[0].resolve(), a.run[1].resolve(), a.workers)
    elif a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new evidence location",
        )
        data = render(*read(work))
        for k, v in data.items():
            write(out / k, v)
        print(json.loads(data["summary.json"])["grid"])
    else:
        print(verify()["grid"])
