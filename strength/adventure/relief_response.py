"""2D: separate a real response to the party from one NPC activating a second team."""

import argparse
import tempfile
from pathlib import Path

from . import feedback_edition as engine
from . import feedback_trials as trials
from . import stone_days as launch
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

PARENT = "bf25b14523a3c101bff87e22230b5a6c7244931218ec5bcf6f3be9e5dac7dd1d"
EVIDENCE = (
    ROOT / "docs/work-notes/adventure-policy-evidence/feedback-20261213/feedback.jsonl"
)
EXTRA = (5241143, 5472899)
TOPICS = ("outside", "outside-watch", "outside-early", "split", "screened", "declined")
MODES = ("previous", "separated", "rain", "strict", "tavern", "tavern-strict")


def scene(path, prior, mode):
    require(mode in MODES and not path.is_relative_to(ROOT), "wrong condition")
    files = {k: (prior / k).read_bytes() for k in verify_bundle(prior, PARENT)}
    if mode != "previous":
        # Only an actual PC rescue effort invokes the printed assistance
        # outside. Other volunteers can still answer the PCs and go inside.
        install(
            files,
            "storm.mjs",
            [
                (
                    "helped=true;waterActive=helperResponse;if(!payload.ok)return;",
                    "helped=true;if(pcIds.includes(_ctx.actorId)&&helperResponse)waterActive=true;if(!payload.ok)return;",
                ),
                (
                    "helped=true;waterActive=helperResponse;",
                    "helped=true;if(pcIds.includes(ctx.actorId)&&helperResponse)waterActive=true;",
                ),
            ],
        )
        if mode != "rain":
            install(
                files,
                "storm.mjs",
                [("{waterActive=true;rescuersActive=true;}", "{rescuersActive=true;}")],
            )
        if mode.startswith("tavern"):
            install(
                files,
                "storm_cove.mjs",
                [
                    (
                        "const targets=new Map([...shells.map(id=>[id,id]),...debris.map",
                        "const targets=new Map([...debris.map",
                    )
                ],
            )
        if mode in ("strict", "tavern-strict"):
            install(
                files,
                "storm.mjs",
                [
                    (
                        "rescuersActive=helperResponse;if(payload.passed&&helperResponse)waterActive=true;",
                        "if(payload.passed&&helperResponse){waterActive=true;rescuersActive=true;}",
                    )
                ],
            )
    # Inspect only after execution. Do not leak the check or later arrival
    # times to the water caster or the person making the request.
    install(
        files,
        "verify.mjs",
        [
            (
                "  return {...verifyFeedback(game,r,world,policy,events),seed:world.seed,label,rankEligible:",
                """  const original={...verifyFeedback(game,r,world,policy,events),seed:world.seed,label,rankEligible:""",
            ),
            (
                "witness:hash(seq)};",
                """witness:hash(seq)};
  const ids=new Set(party);
  const flow=[];
  for(const [step,e]of end.entries()){
    const id=e.actorId;
    const tag=e.adapterId;
    if(tag==='rally'){
      const roll=e.information.find(q=>q.roll).roll;
      assert.ok(ids.has(id)&&roll.dc===12&&roll.passed===(roll.total>=roll.dc));
      flow.push({step,at:e.at,id,act:'rally',passed:roll.passed,total:roll.total});
    }
    if(tag==='cast:'+wet){
      assert.ok(e.payment?.paid&&e.payment.cost.rank>=3);
      flow.push({step,at:e.at,id,act:'rain',rank:e.payment.cost.rank});
    }
    if(['grab','rescue'].includes(tag)){
      const act=ids.has(id)?'onsite':'volunteer';
      flow.push({step,at:e.at,id,act,target:e.declaration.target});
    }
    if(['bucket','quench'].includes(tag)&&!flow.some(f=>f.act==='water')){
      flow.push({step,at:e.at,id,act:'water'});
    }
  }
  return {seed:original.seed,label,prior:hash(original),saved:original.saved,lost:original.lost,arrived:original.arrived,
    state:relief.state,fireOut:r.fireOut,remaining:coveDay.water.filter(t=>t.remaining).map(t=>t.id),brief:original.brief,vane:original.vane,gaps:original.gaps,installed,
    flow,rankEligible:false,original:original.witness};""",
            ),
        ],
    )
    manifest = encode({k: sha(v) for k, v in files.items()})
    dest = path / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=path) as tmp:
            for k, b in files.items():
                write(Path(tmp) / "run" / k, b)
            write(Path(tmp) / "run/manifest.json", manifest)
            (Path(tmp) / "run").rename(dest)
    verify_bundle(dest, dest.name)
    return dest


def conditions():
    original = [x for job in trials.schedule() for x in job]
    new = [
        x
        for n in EXTRA
        for i in range(32)
        for x in trials.original.cases(n + i)
        if x["label"] in TOPICS
    ]
    require(len(original) == 1408 and len(new) == 384, "sample size")
    return original, new


def main(work, workers):
    require(
        not work.is_relative_to(ROOT) and not work.exists(),
        "new external work directory",
    )
    work.mkdir(parents=True)
    prior = engine.build(work)
    original, new = conditions()
    samples = []
    editions = {}
    for mode in MODES:
        folder = scene(work, prior, mode)
        editions[mode] = folder.name
        jobs = (
            original + new
            if mode in ("previous", "separated")
            else [q for q in original if q["label"] in TOPICS] + new
        )
        records = launch.jobs(
            [*launch.NODE, str(folder / "verify.mjs"), str(folder)], jobs, workers, 4
        )
        require(
            all(
                x["world"]["seed"] == r["seed"] and x["label"] == r["label"]
                for x, r in zip(jobs, records, strict=True)
            ),
            "unmatched pair",
        )
        verify_bundle(folder, folder.name)
        write(work / (mode + ".jsonl"), launch.lines(records))
        samples.extend(dict(mode=mode, **r) for r in records)
        print(mode, len(records), flush=True)
    write(
        work / "runs.json",
        encode(
            {
                "source": PARENT,
                "editions": editions,
                "results": digest(samples),
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    main(a.work.resolve(), a.workers)
