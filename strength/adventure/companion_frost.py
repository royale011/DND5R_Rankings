"""4A calibration: hold the 19th-level question fixed and separate the back seat's healing option."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

from . import companion_days as days
from . import companion_stress as stress
from .field_profiles import require
from .live_pilot import ROOT, encode, sha, write

HIGH = "tier-adventure-days/trial/high.mjs"
CLASSES = (
    "Artificer",
    "Barbarian",
    "Bard",
    "Cleric",
    "Druid",
    "Fighter",
    "Monk",
    "Paladin",
    "Ranger",
    "Rogue",
    "Sorcerer",
    "Warlock",
    "Wizard",
)
N = 128


def rules():
    paths = {
        "class/class-bard": "6a5529d642061f3b8c84304051b0c2fe61c1040e930ad39275396460fb9dcf27",
        "spells/spells-xphb": "4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7",
    }
    for key, h in paths.items():
        require(sha((ROOT / "5etools-src/data" / (key + ".json")).read_bytes()) == h, "recheck Word or spell")
    src = ROOT / "5etools-src/data/adventure/adventure-icc.json"
    doc = json.loads(src.read_bytes())["adventureData"][0]["data"]
    require(
        "party of five characters" in str(doc[0]) and "An Adventure for Level 19 Characters" in str(doc[4]),
        "unexpected source chapter",
    )
    return {**paths, "ICC": sha(src.read_bytes())}


@lru_cache(None)
def annotated(program):
    files = json.loads((program / "function-engine.json").read_bytes())
    bodies = {}
    for name, h in files.items():
        body = (program / name).read_bytes()
        require(sha(body) == h, "changed role runtime")
        if name == days.DRIVER:
            marker = b"const bodies=[own,...helpers,rear];"
            require(body.count(marker) == 1, "unreviewed roster")
            body = body.replace(
                marker,
                marker
                + b"""
  if(spec.task!==15||first!==15)throw Error('4A only');
  if(spec.extraGuard){
    const extra=companionSkills(commoner(ref,'Guard'));
    readyCombat(extra);bodies.push(extra);
  }
  world.withholdRearWord=spec.withholdRearWord;""",
            )
        if name == HIGH:
            start = b"for(let r=d.w.spells[name].level;r<=9;r++){"
            pay = b"if(best.pay)a.pay(best.name,best.pay);"
            require(body.count(start) == body.count(pay) == 1, "unreviewed aid decision")
            body = body.replace(
                start,
                b"""if(i===3 && p.cls==='Bard' && name==='Power Word Heal' && d.w.withholdRearWord)continue;
    """
                + start,
            )
            body = body.replace(
                pay,
                pay
                + b"""
  if(i===3 && p.cls==='Bard' && best.name==='Power Word Heal')
      d.w.sceneCount?.('witness:rearWord');""",
            )
        bodies[name] = body
    dest = program.parent / ("frost-" + sha(encode({k: sha(v) for k, v in bodies.items()})))
    for k, data in bodies.items():
        write(dest / k, data)
    return dest


def run_one(ctx, key, level, root):
    program, spec = days.inputs(ctx, key, "same", level, root, N, 24)
    before = days.variant(program)
    verify = annotated(before)
    jobs = [
        dict(j, seed=stress.RECHECK[t % 2], train=stress.TRAIN, helperMode="declared")
        for t, j in enumerate(j for j in spec["jobs"] if j["task"] == 15)
    ]
    require(len(jobs) == 4 and {j["team"] for j in jobs} == {"mixed", "bard"}, "missing support")
    standard = days.invoke(before, {**spec, "jobs": jobs})
    expanded = [
        dict(j, extraGuard=extra, withholdRearWord=hold)
        for extra, hold in ((False, False), (False, True), (True, False))
        for j in jobs
    ]
    outcomes = days.invoke(verify, {**spec, "jobs": expanded})
    rows = []
    for i, (job, obs) in enumerate(zip(expanded, outcomes, strict=True)):
        r = days.extract(job, obs, N, 24)
        base = days.extract(jobs[i % 4], standard[i % 4], N, 24)
        usage = {}
        for actor in ("candidate", "reference"):
            usage[actor] = r[actor]["costs"].pop("witness:rearWord", 0)
            if not job["extraGuard"] and (not job["withholdRearWord"] or job["team"] == "mixed"):
                require(r[actor] == base[actor], "instrumentation interfered with a control")
            if job["team"] == "mixed" or job["withholdRearWord"]:
                require(usage[actor] == 0, "wrong healing seat")
        rows.append(
            dict(
                team=job["team"],
                batch=i % 2,
                fifth=job["extraGuard"],
                withheld=job["withholdRearWord"],
                uses=usage,
                values=stress.score(r),
                free=r["candidate"]["metrics"][3],
                safe=r["candidate"]["metrics"][4],
            )
        )
    return dict(cls=key, level=level, source=sha(days.packed(spec).encode()), engine=verify.name, rows=rows)


def main(work):
    require(not work.exists() and not work.is_relative_to(ROOT), "new external output required")
    work.mkdir(parents=True)
    pin = rules()
    records = []
    with days.cold.Cold(work / "cold") as ctx:
        # The thirteen base classes are an explicit equally represented panel.
        for lv in (17, 18, 19, 20):
            for key in CLASSES:
                records.append(run_one(ctx, key, lv, work))
            print(lv, flush=True)
    write(
        work / "frost.json",
        encode(
            dict(
                records=records,
                perBatch=N,
                screen=24,
                rules=pin,
                rankingEligible=False,
                seeds=stress.RECHECK,
                training=stress.TRAIN,
                program=sha(Path(__file__).read_bytes()),
            )
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    main(p.parse_args().work.resolve())
