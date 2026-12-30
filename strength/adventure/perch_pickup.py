"""A follow-up only when a real in-room fall has left the sapphire on the landing.
Before that event the intervention cannot change a single proposal."""

import argparse
import json
from pathlib import Path

from . import perch_trials as main
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PHASES = ("assisted", "down", "directions")


def eligible(data):
    return (
        data is not None
        and data.get("assistance") is not None
        and any("B13-gem" in r[4] and r[3] == "B13-entry" for r in data["falls"])
    )


def build(src, out, uid, native):
    clone(src, out, native)
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    install(
        files,
        "storm.mjs",
        [
            (
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,held,load",
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,held,ground:id=>league.floor.loose(id),load",
            )
        ],
    )
    install(
        files,
        "split_return.mjs",
        [
            (
                "      if (access.standby() && !inward && currentPassenger()) {",
                """      // Can see a loose item on the shared landing. The usual take
      // checks hand, capacity, zone, ownership and the free interaction.
      if(mission.state==='inside'&&at(u.id)===anchor&&h.ground(u.id)){
        const pick=v.attempts.find(d=>d.adapterId==='take'&&d.channel==='free'&&d.item===gems[1]);
        if(pick)return pick;
      }
      if (access.standby() && !inward && currentPassenger()) {""",
            )
        ],
    )
    return seal(out, files)


def execute(work, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "new directory required")
    from . import perch_ledger as ledger

    out.mkdir(parents=True)
    meta = {
        p: json.loads((work / p / "complete.json").read_bytes())[1]
        for p in ledger.PHASES
    }
    natives = {
        (m, ref): native
        for m, ref, uid, native, batch in main.edge.study.run.parent.batches(False)
    }
    heads = []
    for phase, _, groups in ledger.schedules(meta):
        if phase not in PHASES:
            continue
        src = work / phase
        for (m, ref, _, jobs), header in zip(groups, meta[phase], strict=True):
            uid = header[-2]
            picked = []
            for i, pin in zip(range(0, len(jobs), 48), header[-1], strict=True):
                x, y, rows = json.loads((src / f"{uid}-{i}.json").read_bytes())
                require([x, y] == pin and y == digest(rows), "different starting batch")
                for j, v in enumerate(rows):
                    if eligible(v["after"]):
                        picked.append((i + j, v))
            if not picked:
                continue
            engine = build(src, out, uid, natives[m, bool(ref)])
            qs = [jobs[i][2] for i, _ in picked]
            trials = main.transport.jobs(engine, qs, workers)
            for trial, (_, start) in zip(trials, picked, strict=True):
                require(
                    trial["prior"]
                    == main.reproduce(
                        start["prior"], trial["prior"]["initial"]["prior"]
                    ),
                    "changed approach",
                )
            indices = [i for i, _ in picked]
            a, b = digest(qs), digest(trials)
            key = f"{phase}-{engine.name}.json"
            write(out / key, encode([a, b, trials]))
            heads.append([phase, m, ref, uid, engine.name, indices, a, b])
            print(phase, m, ref, len(qs), flush=True)
    write(
        out / "complete.json",
        encode([sha((HERE / "perch_pickup.py").read_bytes()), heads]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.work.resolve(), a.out.resolve(), a.workers)
