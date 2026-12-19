"""Replay the entire declared survey and matched, separate displacement controls."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import bearing_edition as edition
from . import wing_transfer as source
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

PRIOR = source.bard.PUBLIC
PUBLIC = PRIOR.with_name("bearing-20261216")
STRIDE = 36
CONFIG = {"intent": True, "strict": False, "drift": "off"}
ARMS = {
    "declared": {},
    "incidental": {"intent": False},
    "confirmed": {"drift": "known"},
    "strict": {"drift": "known", "strict": True},
    "direction": {"drift": "no-length"},
    "distance": {"drift": "no-heading"},
    "anchor": {"drift": "return"},
}


def schedule():
    meta, ids = json.loads((PRIOR / "transfer.json").read_bytes())
    rows = iter(ids)
    pool = []
    for file in sorted(PRIOR.glob("transfer-*.jsonl")):
        pool.extend(map(json.loads, file.read_bytes().splitlines()))
    for (m, root, native, cases), header in zip(
        source.schedule(), meta["info"][1], strict=True
    ):
        require(header[:3] == [m, root, native], "wrong source")
        joined, program = header[3], header[5]
        tasks = []
        for role, arm, q in cases:
            _, j, *_ = next(rows)
            surveyed = pool[j] if j is not None else None
            # Conditional comparison of the same declared physical push,
            # selected on the arrival at the corridor, never on success.
            test = (
                arm == "survey"
                and surveyed
                and any(v[0] == 28 for v in surveyed["legs"])
            )
            for name, adjust in ARMS.items():
                if name != "declared" and not test:
                    continue
                job = deepcopy(q)
                job["world"]["situation"]["bearing"] = {**CONFIG, **adjust}
                tasks.append((role, arm, name, job))
        yield m, program, joined, tasks
    require(next(rows, None) is None, "unmatched prior")


def protocol():
    return {
        "parent": sha((PRIOR / "summary.json").read_bytes()),
        "settings": CONFIG,
        "arms": ARMS,
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (*edition.NEW, "bearing_edition.py", "bearing_trials.py")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new external path",
    )
    out.mkdir(exist_ok=True, parents=True)
    spec = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "plan drift")
    heads = []
    for m, uid, native, rows in schedule():
        clone(src, out, native)
        dest = edition.build(src, uid, out)
        stamps = []
        for i in range(0, len(rows), STRIDE):
            pending = [x[-1] for x in rows[i : i + STRIDE]]
            f = out / f"{dest.name}-{i}.json"
            if not f.exists():
                replies = jobs(dest, pending, workers)
                write(f, encode([digest(pending), digest(replies), replies]))
            a, b, data = json.loads(f.read_bytes())
            require(
                a == digest(pending)
                and b == digest(data)
                and len(data) == len(pending),
                "broken reply",
            )
            stamps.append([a, b])
            print(m, i + len(pending), len(rows), flush=True)
        verify_bundle(dest, dest.name)
        heads.append([m, uid, native, dest.name, stamps])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers)
