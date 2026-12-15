"""Replay every previous B13 contact. No rejection by initiative, casualties or success."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import perch_edition as child
from . import treasury_boundary as edge
from . import treasury_transport as transport
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

CONTACTS = ("guide-contact", "hand-contact", "entry-contact")
PLANS = ("recover", "escape", "clear")


def episode(arm, q, prior):
    if prior["last"]["stage"] not in CONTACTS:
        return
    for strategy in PLANS if arm == "edge" else ("recover",):
        case = deepcopy(q)
        case["world"]["situation"]["strategy"] = strategy
        yield arm, strategy, case, prior


def schedules():
    src = edge.study.PUBLIC
    items = iter(map(json.loads, (src / "deliveries.jsonl").read_bytes().splitlines()))
    extra = iter(
        map(json.loads, (edge.PUBLIC / "outcomes.jsonl").read_bytes().splitlines())
    )
    for (m, uid, arms), (g, _, jobs) in zip(
        edge.paired(), edge.study.run.schedule(), strict=True
    ):
        require(g == m, "different method")
        batch = []
        for q, base, before in arms:
            ruler, seed, tag, end = next(extra)
            require(ruler == m and seed == before["seed"], "different perch")
            prior = edge.study.check.prefix(base, q, tag, end)
            batch.extend(episode("edge", q, prior))
        for name, q, base in jobs:
            ruler, k, seed, tag, end = next(items)
            require(
                (ruler, k, seed) == (m, name, base["seed"]), "different first trial"
            )
            if end["stage"] not in CONTACTS:
                continue
            prior = edge.study.check.prefix(base, q, tag, end)
            batch.extend(episode(name, q, prior))
        # Put immediate pickup and retreat on the same seeds first.
        yield m, uid, batch
    require(next(items, None) is None and next(extra, None) is None, "extra result")


def protocol(groups):
    paths = [
        *child.FILES,
        "perch_trials.py",
        "perch_edition.py",
        "treasury_transport.py",
    ]
    return {
        "rankEligible": False,
        "parent": sha((edge.PUBLIC / "summary.json").read_bytes()),
        "code": {k: sha((HERE / k).read_bytes()) for k in paths},
        "groups": [
            [m, engine, digest([[k, t, q] for k, t, q, _ in rows])]
            for m, engine, rows in groups
        ],
    }


def reproduce(prefix, stamp):
    require(
        len(stamp) == 64 and all(x in "0123456789abcdef" for x in stamp),
        "invalid prefix",
    )
    return {**prefix, "initial": {**prefix["initial"], "prior": stamp}}


def execute(source, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "external incomplete destination required",
    )
    groups = list(schedules())
    plan = protocol(groups)
    out.mkdir(parents=True, exist_ok=True)
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "different replay plan")
    heads = []
    native = next(edge.study.run.parent.batches(False))[3]
    for m, uid, batch in groups:
        engine = child.build(source, out, uid, native)
        pins = []
        for i in range(0, len(batch), 48):
            jobs = batch[i : i + 48]
            dest = out / f"{engine.name}-{i}.json"
            requests = [q for _, _, q, _ in jobs]
            if not dest.exists():
                rows = transport.jobs(engine, requests, workers)
                write(dest, encode([digest(requests), digest(rows), rows]))
            x, y, rows = json.loads(dest.read_bytes())
            require(x == digest(requests) and y == digest(rows), "corrupt batch")
            for (k, t, q, prefix), row in zip(jobs, rows, strict=True):
                require(
                    row["prior"] == reproduce(prefix, row["prior"]["initial"]["prior"]),
                    f"modified before contact {m} {k} {t} {prefix['seed']}",
                )
            pins.append([x, y])
            print(m, i + len(rows), len(batch), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, engine.name, pins])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.dest.resolve(), a.workers)
