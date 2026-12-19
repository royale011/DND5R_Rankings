"""One response to the rescue sensitivity: can a third helper change it?

Vary a single roster size in a separate child; never mix this with the day runs.
"""

import argparse
import json
import multiprocessing
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import decision_days, horizon_trials as days, horizon_pressure as fire
from .cove_eye_edition import install
from .field_profiles import _pin, physical_set, require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, verify_bundle, digest

PARENT = "42d121696aa863d99ab115b1600e9ef0dbef912d925760f916141bc50a9ed566"
# These positions repeat 32 starts from each of the pressure batches.
SEEDS = tuple(n + i for n in fire.FIRST for i in range(32))
LABELS = ("outside", "split")
SOURCE = ROOT / "docs/work-notes/adventure-policy-evidence/horizon-20261213"


def extended(parent):
    names = verify_bundle(parent, PARENT)
    data = {n: (parent / n).read_bytes() for n in names}
    install(
        data,
        "storm.mjs",
        [
            (
                "'bucket-2','rescuer-1','rescuer-2']",
                "'bucket-2','rescuer-1','rescuer-2','rescuer-3']",
            ),
            (
                "...pcIds,'rescuer-1','rescuer-2']",
                "...pcIds,'rescuer-1','rescuer-2','rescuer-3']",
            ),
            (
                "activates two distinct altruistic rescuers",
                "activates three distinct altruistic rescuers",
            ),
            (
                "Actual post-collapse bucket work",
                "Three volunteer rescuers. Actual post-collapse bucket work",
            ),
        ],
    )
    manifest = encode({k: sha(v) for k, v in data.items()})
    out = parent.parent / sha(manifest)
    with tempfile.TemporaryDirectory(dir=parent.parent) as tmp:
        for n, value in data.items():
            write(Path(tmp) / "bundle" / n, value)
        write(Path(tmp) / "bundle/manifest.json", manifest)
        (Path(tmp) / "bundle").rename(out)
    verify_bundle(out, out.name)
    return out


def cases(seed):
    return [a for a in fire.cases(seed) if a["team"] in LABELS]


def one(path, seed):
    return decision_days.execute([fire.DRIVER, path, encode(cases(seed)).decode()])


def measure(rows, base):
    def address(r):
        return r["seed"], r["team"], r["cast"]

    require(
        [address(r) for r in rows] == [address(r) for n in SEEDS for r in cases(n)],
        "missing case",
    )
    old = [r for r in base if r["team"] in LABELS and r["seed"] in SEEDS]
    require([address(r) for r in old] == [address(r) for r in rows], "unaligned teams")
    result = {}
    for team in LABELS:
        for cast in (False, True):

            def verify_pair(before, after):
                require(
                    not before["rankEligible"] and not after["rankEligible"],
                    "unexpected release",
                )
                return fire.score(before, "fixed", 3)[0], fire.score(after, "fixed", 3)[
                    0
                ]

            pairs = [
                verify_pair(x, y)
                for x, y in zip(old, rows, strict=True)
                if x["team"] == team and x["cast"] == cast
            ]
            first, later = zip(*pairs)
            result[team + ("/cast" if cast else "/hold")] = dict(
                n=len(pairs),
                saved=[sum(first), sum(later)],
                allThree=[first.count(3), later.count(3)],
                up=sum(a < b for a, b in pairs),
                down=sum(a > b for a, b in pairs),
                thirds=sum(
                    any(who == "rescuer-3" and at < 18 for who, _, at in r["attempts"])
                    for r in rows
                    if r["team"] == team and r["cast"] == cast
                ),
            )
    return result


def run(work, base, workers):
    require(
        not work.exists() and not work.resolve().is_relative_to(ROOT),
        "new external directory required",
    )
    previous = list(
        map(json.loads, (SOURCE / "pressure.jsonl").read_bytes().splitlines())
    )
    report = json.loads((SOURCE / "pressure.json").read_bytes())
    require(
        digest(previous) == report["observations"]
        and report["plan"]["edition"] == PARENT,
        "wrong control group",
    )
    cpus = physical_set(workers)
    folder = extended(days.edition.build(work, base))
    settings = dict(
        edition=folder.name,
        parent=PARENT,
        prior=digest(previous),
        rankEligible=False,
        programs={
            f.name: sha(f.read_bytes())
            for f in (fire.DRIVER, Path(fire.__file__), Path(__file__))
        },
        seeds=SEEDS,
        cases=cases(0),
    )
    write(work / "plan.json", encode(settings))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_pin,
        initargs=(cpus,),
    ) as pool:
        rows = [
            r
            for job in [pool.submit(one, folder, n) for n in SEEDS]
            for r in job.result()
        ]
    verify_bundle(folder, folder.name)
    verify_bundle(work / days.cove.NATIVE, days.cove.NATIVE)
    require(
        all(sha((HERE / f).read_bytes()) == v for f, v in settings["programs"].items()),
        "changed program",
    )
    write(work / "staff.jsonl", b"".join(encode(r) + b"\n" for r in rows))
    write(
        work / "staff.json",
        encode(
            dict(
                plan=settings,
                observations=digest(rows),
                results=measure(rows, previous),
            )
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work, a.base, a.workers)
