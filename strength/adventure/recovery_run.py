"""Paired rescue trials. One original party and one itinerary per score."""

import argparse
import json
from pathlib import Path

from . import recovery_edition as engine
from . import stone_days as batch
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

SCRIPT = HERE / "recovery_episode.mjs"
MODES = ("ordinary", "react", "hurry")
FRONT = ("prior", "medic", "combined")
STUDY = {
    "prior": ["stand"],
    "observe": [
        "stand",
        "wake",
        "hold",
        "low",
        "ten",
        "high",
        "donor",
        "noDeal",
        "repeat",
        "delayed",
        "dark",
        "lit",
    ],
    "vigil": ["wake"],
    "medic": ["stand", "wake", "low", "ten", "repeat"],
    "volunteer": ["stand"],
    "buddy": ["stand"],
    "patrol": ["stand"],
    "carry": ["stand"],
    "combined": ["stand", "wake", "low"],
}
PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/rescue-20261214"


def read(path):
    return list(map(json.loads, path.read_bytes().splitlines()))


def source():
    rows = [
        r for r in read(engine.EVIDENCE / "extra.jsonl") if r["stage"] == "selective"
    ]
    packets = json.loads((engine.EVIDENCE / "programs.json").read_bytes())["selective"]
    require(
        all(packets["editions"][k] == h for k, h in engine.PARENTS.items()),
        "wrong assembly policy",
    )
    sample = [
        r for r in read(engine.EVIDENCE / "waiting.jsonl") if r["stage"] == "selective"
    ]
    require(
        len(sample) == 30 and sum(len(r["patients"]) for r in sample) == 46,
        "different unfinished group",
    )
    require(
        len(rows) == 1792
        and len({(x["choice"], x["seed"]) for x in rows}) == len(rows),
        "different starts",
    )
    return rows, sample, set(packets["extra"])


def jobs(folder, requests, workers, detail=False):
    return batch.jobs(
        [*batch.NODE, str(SCRIPT), str(folder)], requests, workers, 1 if detail else 5
    )


def build(work, previous=None):
    old = engine.cold(work / "base") if previous is None else Path(previous).resolve()
    versions = {
        key: engine.build(work / "episodes", old / ptr, ptr)
        for key, ptr in engine.PARENTS.items()
    }
    versions["ordinary"] = versions["hurry"]
    return versions


def interventions(versions, out, workers):
    rows, _sample, _fresh = source()
    all_rows = []
    for mode in MODES:
        base = [x for x in rows if x["choice"] == mode]
        for policy in FRONT:
            req = [
                {"seed": x["seed"], "choice": mode, "policy": policy, "plan": "stand"}
                for x in base
            ]
            bunch = jobs(versions[mode], req, workers)
            for a, b in zip(base, bunch, strict=True):
                require(
                    b["seed"] == a["seed"]
                    and b["choice"] == mode
                    and b["policy"] == policy,
                    "ordering",
                )
                if policy == "prior":
                    require(
                        a["prefix"] == b["prefix"]
                        and a["dead"] == b["dead"]
                        and a["stopped"] == b["reason"]
                        and a["clear"] == bool(b["credit"]["withdrawal"])
                        and a["full"] == bool(b["credit"]["entry"]),
                        "changed first approach " + mode + ":" + str(a["seed"]),
                    )
            all_rows += bunch
            print(
                mode,
                policy,
                len(bunch),
                sum(bool(r["credit"]["withdrawal"]) for r in bunch),
                flush=True,
            )
            write(out / (mode + "-" + policy + ".jsonl"), batch.lines(bunch))
    write(out / "opening.jsonl", batch.lines(all_rows))
    return all_rows


def comparisons(versions, out, workers):
    _, stops, _ = source()
    records = []
    for mode in ("react", "hurry"):
        req = [
            {
                "seed": x["seed"],
                "choice": mode,
                "policy": policy,
                "plan": plan,
                "detail": True,
            }
            for policy, plans in STUDY.items()
            for plan in plans
            for x in stops
            if x["choice"] == mode
        ]
        rows = jobs(versions[mode], req, workers, True)
        for x, y in zip(rows, req, strict=True):
            require(
                all(x[k] == y[k] for k in ("policy", "plan", "choice", "seed")),
                "case mismatch",
            )
        print(mode, "after", len(rows), flush=True)
        records.extend(rows)
    write(out / "scene.jsonl", batch.lines(records))
    return records


def main(work, workers):
    require(
        not work.is_relative_to(ROOT) and not work.exists(),
        "new external path required",
    )
    work.mkdir(parents=True)
    versions = build(work)
    scene = comparisons(versions, work, workers)
    table = interventions(versions, work, workers)
    for path in versions.values():
        verify_bundle(path, path.name)
    write(
        work / "run.json",
        encode(
            {
                "rankEligible": False,
                "versions": {m: p.name for m, p in versions.items()},
                "source": digest(source()[0]),
                "scene": digest(scene),
                "table": digest(table),
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    main(args.work.resolve(), args.workers)
