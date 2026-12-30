"""Registered B12 decisions from the complete two-roster panel."""

import argparse
import csv
import json
import time
from copy import deepcopy
from pathlib import Path

from . import cavern_edition as edition
from . import tabletop_cases as base
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

PUBLIC = base.PUBLIC.with_name("cavern-20261217")
STRIDE = 32
# A policy is committed before the first B12 turn. Guard response,
# injury and the volume die never determine entry to the sample.
ARMS = {
    "ordinary": (1, 1, "judged", "standard"),
    "quiet": (1, 1, "quiet", "standard"),
    "first": (1, 1, "first", "standard"),
    "out": (1, 1, "last", "standard"),
    "uncovered": (0, 1, "judged", "standard"),
    "hold": (1, 0, "judged", "standard"),
    "cautious": (1, 2, "judged", "standard"),
    "repeat": (2, 1, "judged", "standard"),
    "open": (1, 1, "judged", "open"),
    "private": (1, 1, "judged", "private"),
    "legacy": (0, 0, "quiet", "standard"),
}


def sample():
    path = base.PUBLIC / "depth.csv"
    require(
        sha(path.read_bytes())
        == json.loads((base.PUBLIC / "summary.json").read_bytes())["files"][path.name],
        "unverified observations",
    )
    with path.open(encoding="utf-8-sig") as src:
        rows = [
            (r["grid"], r["team"], r["seat"], r["plan"], int(r["seed"]))
            for r in csv.DictReader(src)
        ]
    require(len(set(rows)) == len(rows), "duplicate opening")
    return set(rows)


def variant(j, arm):
    renew, caution, call, table = ARMS[arm]
    q = deepcopy(j[-1])
    cfg = q["world"]["situation"]
    cfg["cavern"] = {"reserve": renew, "caution": caution, "call": call}
    cfg["signal"]["style"] = table
    return (*j[:-1], q)


def schedule(keys=None):
    active = sample()
    for (m, _, native, group), h in zip(
        base.schedule("scout"), edition.info(), strict=True
    ):
        require(m == h[0] and native == h[2], "foreign group")
        batch = []
        for job in group:
            k = base.identity(m, job)
            if k not in active:
                continue
            for arm in ("ordinary",) if keys is None else keys.get(k, ()):
                batch.append((arm, variant(job, arm)))
        yield m, h[3], native, batch


def protocol():
    return {
        "ancestor": sha((base.PUBLIC / "summary.json").read_bytes()),
        "arms": ARMS,
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (
                *edition.NEW,
                edition.PARENT.name,
                "cavern_edition.py",
                "cavern_trial.py",
            )
        },
    }


def run(src, out, workers, keys=None):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "use external output",
    )
    out.mkdir(exist_ok=True, parents=True)
    plan = {
        "version": digest(protocol()),
        "jobs": digest(sorted(keys.items())) if keys is not None else None,
    }
    file = out / "plan.json"
    if not file.exists():
        write(file, encode(plan))
    require(file.read_bytes() == encode(plan), "configuration changed")
    headers = []
    for m, uid, native, batch in schedule(keys):
        clone(src, out, native)
        app = edition.build(src, uid, out)
        start = time.monotonic()
        records = []
        for i in range(0, len(batch), STRIDE):
            part = batch[i : i + STRIDE]
            tasks = [j[-1] for arm, j in part]
            file = out / f"{app.name}-{i}.json"
            if not file.exists():
                rows = jobs(app, tasks, workers)
                write(file, encode([digest(tasks), digest(rows), rows]))
            a, b, rs = json.loads(file.read_bytes())
            require(
                a == digest(tasks) and b == digest(rs) and len(tasks) == len(rs),
                "wrong results",
            )
            records.append([a, b])
            print(
                m,
                i + len(rs),
                len(batch),
                round(time.monotonic() - start, 2),
                flush=True,
            )
        verify_bundle(app, app.name)
        headers.append([m, uid, native, app.name, records])
    write(out / "complete.json", encode([plan, headers]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--ordinary", type=Path)
    arg = p.parse_args()
    keys = None
    if arg.ordinary:
        from .cavern_screen import selection

        keys = selection(arg.ordinary.resolve())
    run(arg.src.resolve(), arg.out.resolve(), arg.workers, keys)
