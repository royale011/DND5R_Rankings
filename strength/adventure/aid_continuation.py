"""Separate the aftermath clock from what the team earned during the fire."""

import argparse
import json
from pathlib import Path

from . import aid_edition as ed
from . import aid_trials
from . import relief_response as study
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

WAITS = (60, 3600, 10800, 14400)
MODES = ("hold", "watch", "closing", "early")
EXCEPTIONS = ("declined-skip", "declined-ready", "declined-ready-rest")
CASES = (*MODES, *(f"declined-{n}" for n in WAITS), *EXCEPTIONS)


def extend(work, base, arm):
    require(arm in ed.ARMS, "wrong seat")
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, base.name)}
    files["aid_handover.mjs"] = (HERE / "aid_handover.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            (
                "let order=null,relief=null;",
                "let order=null,relief=null,abandonAt=null;",
            ),
            (
                "fireStarted&&!fireDone&&clock()===fireAt",
                "fireStarted&&!fireDone&&clock()===abandonAt",
            ),
            (
                "fireState:()=>({fireDone,waterActive})",
                "fireState:()=>({fireDone,waterActive,helped})",
            ),
            ("skip=[],decline=false", "skip=[],decline=false,wait=null"),
            (
                "session.schedule({at:clock(),adapterId:system.id,event:'abandon'",
                """check(Number.isSafeInteger(wait)&&wait>0&&clock()+wait<nightAt,'unbound external wait');
      abandonAt=clock()+wait;
      session.schedule({at:abandonAt,adapterId:system.id,event:'abandon'""",
            ),
            (
                """session.advanceTo(clock());
      relief={...evacuated(),at:clock(),state:'declined'};
      missing('Refusal consequences fixed by the chapter; time until the village recovers is unknown');""",
                """session.advanceTo(abandonAt);
      check(fireOut&&victims.every(id=>npc.get(id).dead),'unresolved nonintervention');
      relief={...evacuated(),at:clock(),state:'declined'};
      fireDone=true;""",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "const facts=['two blue sapphire eyes stolen','six-mile coastal trail','restore both eyes before nightfall'];",
                """const friendly=fireState().helped;
        const facts=['two elemental gems stolen','six-mile coastal trail','restore both eyes before nightfall',
          friendly?'friendly':'hostile'];
        if(friendly)facts.push('blue sapphire eyes');
        check(friendly||!survey,'no special briefing without help');""",
            )
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "import {firePlan",
                "import {handover} from './aid_handover.mjs';\nimport {firePlan",
            ),
            (
                """policy:response(rain,firePlan,rescuePolicy)""",
                """policy:response(rain==='closing'?'save':rain,firePlan,rescuePolicy)""",
            ),
            (
                "if(s.result().relief?.state!=='clear')return end();",
                """if(!['declined','clear'].includes(s.result().relief?.state))return end();
  if(!handover(s,{action,turn,closing:rain==='closing'}))return end();""",
            ),
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {observe}",
                "import {verifyHandover} from './aid_handover.mjs';\nimport {observe}",
            ),
            (
                "if(relief.state!=='clear'){",
                "if(!['clear','declined'].includes(relief.state)){",
            ),
            (
                "witness:observe({game",
                "handover:verifyHandover({events,game,r,first,policy,actions}),witness:observe({game",
            ),
        ],
    )
    return ed.seal(work, files)


def requests():
    jobs = []
    for q in aid_trials.schedule()["seat"]:
        label = q["label"]
        if label == "declined":
            for n in WAITS:
                jobs.append(
                    dict(
                        q,
                        label=f"declined-{n}",
                        policy=dict(q["policy"], fire={"decline": True, "wait": n}),
                    )
                )
            for other in EXCEPTIONS:
                field = dict(q["world"]["field"])
                if other != "declined-skip":
                    field["opening"] = "recon"
                jobs.append(
                    dict(
                        q,
                        label=other,
                        world=dict(q["world"], field=field),
                        policy=dict(
                            q["policy"],
                            rest=other == "declined-ready-rest",
                            fire={"decline": True, "wait": 14400},
                        ),
                    )
                )
        elif label in ("outside", "outside-early", "outside-watch"):
            tag = {
                "outside": "hold",
                "outside-early": "early",
                "outside-watch": "watch",
            }[label]
            jobs.append(dict(q, label=tag))
            if tag == "hold":
                jobs.append(
                    dict(q, label="closing", policy=dict(q["policy"], rain="closing"))
                )
    # The wait is a controlled condition, not a random draw. Keep two
    # independent blocks of 16 fresh seeds for each delayed response.
    keep = {n + i for n in aid_trials.EXTRA for i in range(16)}
    return [q for q in jobs if q["label"] in MODES or q["world"]["seed"] in keep]


def execute(work, workers):
    require(
        not work.is_relative_to(ROOT) and not (work / "follow.json").exists(),
        "new continuation required",
    )

    parent = json.loads((work / "runs.json").read_bytes())
    jobs = requests()
    groups = {}
    for arm in ed.ARMS:
        base = work / parent["cases"]["seat-" + arm]["edition"]
        f = extend(work, base, arm)
        print(arm, len(jobs), f.name, flush=True)
        rows = study.launch.jobs(
            [*study.launch.NODE, str(f / "verify.mjs"), str(f)], jobs, workers, 3
        )
        require(
            all(
                (r["seed"], r["label"], r["witness"]["kind"])
                == (q["world"]["seed"], q["label"], arm)
                for q, r in zip(jobs, rows, strict=True)
            ),
            "continuation order",
        )
        verify_bundle(f, f.name)
        write(work / ("after-" + arm + ".jsonl"), study.launch.lines(rows))
        groups[arm] = {"edition": f.name, "records": digest(rows)}
    write(
        work / "follow.json",
        encode(
            {
                "schedule": digest(jobs),
                "parent": digest(parent),
                "cases": groups,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    execute(args.work.resolve(), args.workers)
