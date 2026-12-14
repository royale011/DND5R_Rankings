"""Match the Guide's actual attempts across both parties. Test placement separately."""

import argparse
import hashlib
import json
from pathlib import Path

from . import aid_edition as old
from . import harbor_pairs as pairs
from . import stone_days as runner
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

PLACES = ("original", "slope", "raised")
FOCUS = (
    pairs.team.REF,
    "Wizard:10:0:0:0:0",
    "Sorcerer/Draconic Sorcery/XPHB:10:0:0:0:0",
    "Cleric/Light Domain/XPHB:10:0:0:0:0",
)
MAP_SHA = "57fb09217fe3fe4c9d6ebbf20e7d9d94d532e9567f19f91b84c2c2340988b57f"


def face(seed, place, skill, attempt):
    for retry in range(32):
        text = json.dumps(
            ["2D/guide/v1", seed, place, skill, attempt, 0, retry],
            separators=(",", ":"),
        )
        num = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
        if num < 2**32 - 2**32 % 20:
            return num % 20 + 1
    raise ValueError("exhausted dice stream")


def face_controls():
    # Exactly one opening per first successful total. Not a player prior.
    out = {}
    for n in range(8191241, 8192241):
        die = face(n, "cove", "Stealth", 1)
        if die >= 8:
            out.setdefault(die, n)
        if len(out) == 13:
            break
    require(set(out) == set(range(8, 21)), "incomplete qualifying dice")
    return sorted(out.items())


def schedule(subjects, place):
    require(place in PLACES, "unbound placement")
    jobs = pairs.schedule(subjects) if place == "original" else []
    for _, seed in face_controls():
        for key in subjects:
            if key not in FOCUS:
                continue
            for partner in pairs.HOSTS:
                job = pairs.case(seed, key, partner, 0, "lair")
                jobs.append(dict(job, label="position"))
    return jobs


def branch(work, group, place):
    require(place in PLACES, "unknown geometry")
    base = work / group["edition"]
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, group["edition"])}
    files["harbor_rolls.mjs"] = (HERE / "harbor_rolls.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            (
                "import {embark,land}",
                "import {guideChecks} from './harbor_rolls.mjs';\nimport {embark,land}",
            ),
            (
                "const physicalChecks=(id,skill,dc,adv=false)=>{",
                "const guide=guideChecks(seed);\n  const physicalChecks=(id,skill,dc,adv=false)=>{",
            ),
            (
                "const faces=[dice.die(20),...(adv?[dice.die(20)]:[])],raw=",
                """const faces=id==='rogue'&&['Stealth','Tools'].includes(skill)?guide(at(id),skill,adv):
        [dice.die(20),...(adv?[dice.die(20)]:[])],raw=""",
            ),
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {delivery}",
                "import {observed} from './harbor_rolls.mjs';\nimport {delivery}",
            ),
            (
                "team:checkCrew(",
                "observations:observed(game,events,actions,hash),team:checkCrew(",
            ),
        ],
    )
    if place != "original":
        # Keep the landing, eye path, guardians and durations up to the
        # landing fixed. Walk the marked stairs to the +40 ft ledge only in
        # the raised condition. The hoard itself is not printed at this point.
        last = (
            "['B13-hoard',29,13]"
            if place == "slope"
            else "['B13-foot',29,13],['B13-stairs',27,12,20],['B13-rim',25,11,40],['B13-hoard',24,10,40]"
        )
        install(
            files,
            "horizon_map.mjs",
            [
                (
                    "['B13-cover',31,20],['B13-hoard',30,22]",
                    "['B13-cover',29,16]," + last,
                ),
                (
                    "([name,x,y])=>[name,x*5,y*5,0]",
                    "([name,x,y,height=0])=>[name,x*5,y*5,height]",
                ),
            ],
        )
    return old.seal(work, files)


def run(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "matched.json").exists(),
        "external work directory required",
    )
    base = json.loads((work / "teams.json").read_bytes())
    results = []
    for part in base["groups"]:
        for place in PLACES:
            jobs = schedule(part["subjects"], place)
            if not jobs:
                continue
            verify_bundle(work / part["native"], part["native"])
            folder = branch(work, part, place)
            print(len(results) + 1, len(jobs), place, folder.name, flush=True)
            target = work / (folder.name + ".jsonl")
            if target.exists():
                rows = list(map(json.loads, target.read_bytes().splitlines()))
            else:
                rows = runner.jobs(
                    [*runner.NODE, str(folder / "verify.mjs"), str(folder)],
                    jobs,
                    workers,
                    2,
                )
            verify_bundle(folder, folder.name)
            require(
                len(rows) == len(jobs)
                and all(
                    (r["label"], r["seed"], r["team"]["subject"], r["team"]["partner"])
                    == (
                        q["label"],
                        q["world"]["seed"],
                        q["world"]["subject"],
                        q["world"]["partner"],
                    )
                    for r, q in zip(rows, jobs, strict=True)
                ),
                "unpaired guide",
            )
            if not target.exists():
                write(target, runner.lines(rows))
            results.append(
                {
                    "parent": part["edition"],
                    "edition": folder.name,
                    "placement": place,
                    "plan": digest(jobs),
                    "records": digest(rows),
                }
            )
    write(
        work / "matched.json",
        encode({"teams": digest(base), "groups": results, "rankEligible": False}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    arg = p.parse_args()
    run(arg.work.resolve(), arg.workers)
