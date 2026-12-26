"""Natural controls in the hearing and negotiation. Compare identical later tasks."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import memory_hearing_edition, parley_edition
from .cove_eye_edition import install
from .draw_trials import keep
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

SEEDS = tuple(start + i for start in (37754101, 38174581) for i in range(32))


def child(root, day):
    program = memory_hearing_edition if day == "2C" else parley_edition
    p = program.build(root)
    body = edition.files(p)
    folder = "" if day == "2C" else "adventure/"
    name = folder + ("memory_hearing.mjs" if day == "2C" else "parley.mjs")
    body[name] = b"import {jobs as diceFor} from './draw_jobs.mjs';\n" + body[name]
    edition.add(body, "draw_jobs.mjs", folder)
    if day == "2C":
        install(
            body,
            name,
            [
                (
                    "bindHearing(core,new Set(receiving),moveRecipientAt)",
                    'bindHearing(core,new Set(receiving),moveRecipientAt,diceFor("2C",seed))',
                ),
                (
                    "function bindHearing(core,scope,moveRecipientAt)",
                    "function bindHearing(core,scope,moveRecipientAt,job)",
                ),
                (
                    "function roll(skill,dc,advantage=false) {",
                    "function roll(label,skill,dc,advantage=false) {\n    const d=job(label);",
                ),
                ("roll('Perception',14)", "roll('search-treeline','Perception',14)"),
                ("roll('Persuasion',16)", "roll('interrupt-baduk','Persuasion',16)"),
                (
                    "roll(ctx.attempt.method,16,",
                    'roll("seek-peace",ctx.attempt.method,16,',
                ),
                ("2:1},()=>dice.die(20))", "2:1},()=>d(20))"),
                (
                    "const face=dice.die(20),modifier=sources[key]",
                    "const face=job('fog',target)(20),modifier=sources[key]",
                ),
            ],
        )
    else:
        install(
            body,
            name,
            [
                (
                    "const cfg=scenario(input),dice=",
                    "const cfg=scenario(input),pairedDie=diceFor('4B',cfg.seed),dice=",
                ),
                (
                    "function check(id,skill,dc,attitude='indifferent'){",
                    "function check(roll,id,skill,dc,attitude='indifferent'){",
                ),
                (
                    "faces=[dice.die(20)];if(adv!==dis)faces.push(dice.die(20))",
                    "faces=[roll(20)];if(adv!==dis)faces.push(roll(20))",
                ),
                (
                    "resolve({actorId:id,attempt:{target:t,approach:a}})",
                    "resolve({actorId:id,attempt:{target:t,approach:a,request:goal}})",
                ),
                (
                    "?check(id,'Persuasion',",
                    "?check(pairedDie('urge',t,goal),id,'Persuasion',",
                ),
                (
                    "?check(id,'Sleight of Hand',",
                    "?check(pairedDie('unlock'),id,'Sleight of Hand',",
                ),
                (
                    "face:dice.die(20),modifier:member(id)",
                    "face:pairedDie('alarm',id)(20),modifier:member(id)",
                ),
            ],
        )
    return p, edition.seal(p.parent, body)


def run(root, workers):
    require(not root.is_relative_to(ROOT), "external work required")
    root.mkdir(parents=True, exist_ok=True)
    bases = list(
        zip(child(root / "city", "2C"), child(root / "parley", "4B"), strict=True)
    )
    caller = HERE / "draw_social.mjs"
    version = {
        "assemblies": [[a.name, b.name] for a, b in bases],
        "arms": ["shared", "separate"],
        "seeds": list(SEEDS),
        "caller": sha(caller.read_bytes()),
        "draws": sha((HERE / "draw_jobs.mjs").read_bytes()),
        "rankEligible": False,
    }
    keep(root / "cases.json", encode(version))
    jobs = []
    files = []
    for name, (city, court) in zip(version["arms"], bases, strict=True):
        for j in range(0, len(SEEDS), 4):
            payload = []
            for seed in SEEDS[j : j + 4]:
                path = root / (name + "-" + str(seed) + ".json")
                files.append(path)
                if not path.exists():
                    payload.append({"seed": seed, "dest": str(path)})
            if payload:
                jobs.append(
                    Job(
                        name + str(j),
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(caller),
                            str(city),
                            str(court),
                            json.dumps(payload),
                        ],
                        timeout=120,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
    if jobs:
        for r in run_jobs(jobs, workers):
            require(
                r.exitcode == 0 and not r.error and not r.timed_out,
                r.key + " " + r.stderr.decode(errors="replace")[-850:],
            )
    for pair in bases:
        for v in pair:
            verify_bundle(v, v.name)
    keep(
        root / "done.json", encode([digest(json.loads(p.read_bytes())) for p in files])
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.root.resolve(), args.workers)
