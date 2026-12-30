"""Compare sharing one publicly identified target with avoiding all affected enemies."""

import json
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import triboar_trials as run


def alter(folder, root):
    files = opened(folder)
    change(
        files,
        "adventure/giants_turns.mjs",
        [
            ("const affected=new Map();", "const affected=new Map();let focus=null;"),
            (
                "!['pattern','team'].includes(streetMode)",
                "!['pattern','team','focus'].includes(streetMode)",
            ),
            (
                "   const area=aim.best;",
                """   const area=aim.best;
   // Agree at casting time. Players must see both the cue and its
   // referent, and only attack it while it is still a visible foe.
   const target=foes.find(t=>t.id===mark.id&&t.kind==='Fire Giant')??
     foes.find(t=>t.kind==='Fire Giant'&&t.working)??foes.find(t=>t.kind==='Fire Giant');
   if(target){
     const participants=pcs.filter(w=>able(w.actor)&&visible(w,pc)&&visible(w,byId.get(target.id))).map(w=>w.id);
     focus={id:target.id,participants,at:frame.now,round};
     report('signal',focus);
   }""",
            ),
            (
                "   if(streetMode!=='team'||!affected.size)return chooseGiantsAction(v);",
                """   if(streetMode!=='focus'||!affected.size||!focus||!focus.participants.includes(v.id))return chooseGiantsAction(v);
   const active=v.foes.find(t=>t.id===focus.id&&!t.visiblyLeaving);
   if(!active||v.foes.some(t=>t.holdingFragment))return chooseGiantsAction(v);""",
            ),
            (
                "const avoid=v.foes.filter(t=>affected.get(t.id)?.missedBy.has(v.id))",
                "const avoid=v.foes.filter(t=>t.id!==active.id&&affected.get(t.id)?.missedBy.has(v.id))",
            ),
            ("   if(!avoid.length)return chooseGiantsAction(v);", ""),
            (
                "   const alt=chooseGiantsAction({...v,foes:",
                "   const alt=chooseGiantsAction({...v,order:{...v.order,target:active.id},foes:",
            ),
            (
                "report('avoid',{id:v.id,avoid,next:alt.main,target:alt.target??null});",
                "report('avoid',{id:v.id,focus:active.id,avoid,next:alt.main,target:alt.target??null});",
            ),
            (
                "   if(affected.has(target.id))awaken",
                """   if(isGiant(target))report('giant-life',{id:target.id,before:before.hp,hp:a.hp,cause});
   if(affected.has(target.id))awaken""",
            ),
        ],
    )
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return seal(root / "programs", files)


def packets(source, prior, root):
    versions = {}
    for q, folder, old, where in run.cases(source, prior, False):
        if folder not in versions:
            versions[folder] = alter(folder, root)
        variation = versions[folder]
        dest = root / "results" / variation.name / where.name
        yield q, folder, where, variation, dest


def exercise(source, prior, root, n):
    require(1 <= n <= 16 and not root.resolve().is_relative_to(ROOT), "external only")
    jobs = []
    for q, folder, where, alt, path in packets(source, prior, root):
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        args = {"input": q, "where": str(path), "policies": ["focus"]}
        cmd = [
            "node",
            "--v8-pool-size=1",
            str(prior / "capture.mjs"),
            str(alt),
            "2A",
            json.dumps([args]),
        ]
        jobs.append(
            Job(
                digest(q),
                cmd,
                timeout=540,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    for i in range(0, len(jobs), 48):
        errors = []
        for v in run_jobs(jobs[i : i + 48], n):
            if v.error or v.timed_out or v.exitcode or v.stdout_truncated:
                errors.append([v.key, v.stderr.decode(errors="replace")[:1250]])
        require(not errors, str(errors[:1]))
        print(min(i + 48, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    exercise(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
