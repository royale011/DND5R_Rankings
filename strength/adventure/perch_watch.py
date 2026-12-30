"""Isolate the retained eye and the missed appointment. Preserve every trigger."""

import argparse
import json
from pathlib import Path

from . import perch_reserve as reserve
from . import perch_trials as earlier
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def batches(headers):
    for (m, source, rows), (g, s, base, _) in zip(
        earlier.schedules(), headers, strict=True
    ):
        require((m, source) == (g, s), "unmatched room")
        jobs = []
        for name, strategy, q, prior in rows:
            if strategy != "recover":
                continue
            for plan in (reserve.PLANS if name == "edge" else ("standard",)):
                jobs.append((name, plan, reserve.order(q, plan), prior))
        yield m, base, jobs


def begin(prior, stamp, plan):
    normal = earlier.reproduce(prior, stamp)
    if plan != "standard":
        return normal
    first = normal["next"]
    eye = first["eye"]
    require(eye["sensor"]["status"] == "visualized", "no scouting")
    adjusted = {**eye, "sensor": {**eye["sensor"], "status": "watching"}}
    return {**normal, "next": {**first, "eye": adjusted}}


def protocol(groups):
    return {
        "rankEligible": False,
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "perch_reserve.py",
                "perch_watch.py",
                "backup_order.mjs",
                "shore_aid.mjs",
                "shuttle_dock.mjs",
                "backup_edition.py",
                "backup_consent.py",
                "backup_handoff.py",
                "shore_trials.py",
                "shuttle_edition.py",
            )
        },
        "groups": [
            [m, u, digest([[k, t, q] for k, t, q, _ in jobs])] for m, u, jobs in groups
        ],
    }


def execute(src, dest, workers):
    require(
        not dest.is_relative_to(ROOT)
        and not dest.is_relative_to(src)
        and not (dest / "complete.json").exists(),
        "external destination",
    )
    dest.mkdir(parents=True, exist_ok=True)
    tag, earlier_heads = json.loads((src / "complete.json").read_bytes())
    require(
        tag == digest(earlier.protocol(list(earlier.schedules()))), "changed baseline"
    )
    groups = list(batches(earlier_heads))
    plan = protocol(groups)
    if not (dest / "plan.json").exists():
        write(dest / "plan.json", encode(plan))
    require((dest / "plan.json").read_bytes() == encode(plan), "job changed")
    heads = []
    native = next(earlier.edge.study.run.parent.batches(False))[3]
    for m, uid, jobs in groups:
        engine = reserve.build(src, dest, uid, native)
        pins = []
        for i in range(0, len(jobs), 48):
            batch = jobs[i : i + 48]
            p = dest / f"{engine.name}-{i}.json"
            requests = [q for _, _, q, _ in batch]
            if not p.exists():
                rows = earlier.transport.jobs(engine, requests, workers)
                write(p, encode([digest(requests), digest(rows), rows]))
            a, b, rows = json.loads(p.read_bytes())
            require(a == digest(requests) and b == digest(rows), "receipt changed")
            for (k, policy, q, prior), r in zip(batch, rows, strict=True):
                require(
                    r["prior"] == begin(prior, r["prior"]["initial"]["prior"], policy),
                    f"missed deadline prefix {m} {k} {policy} {prior['seed']}",
                )
            pins.append([a, b])
            print(m, i + len(rows), len(jobs), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, engine.name, pins])
    write(dest / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.src.resolve(), a.dest.resolve(), a.workers)
