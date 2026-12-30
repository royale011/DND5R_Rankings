"""Only extend an existing resident's retreat after arrival, by one street length."""

import json
import sys
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import triboar_trials as main


def observer():
    js = main.driver()
    key = "    spells:h.referee.registry.area(),"
    require(js.count(key) == 1, "no street observation")
    return js.replace(
        key,
        """    exitLog:log.filter(t=>t.action==='civilian-arrived'||t.action==='damage'&&t.id.startsWith('civil-')||
          t.action==='npc-death-save'&&t.id.startsWith('civil-')||t.action==='movement-budget'&&t.id.startsWith('civil-')&&t.from[1]<=-240),
    prefix:digest(log.slice(0,log.findIndex(t=>t.action==='civilian-arrived'))),
    spells:h.referee.registry.area(),""",
    )


def edition(source, target):
    files = opened(source)
    change(
        files,
        "adventure/giants_turns.mjs",
        [
            (
                "   const goal=r.destination??[-50,-250];",
                """   if(streetMode==='south'&&r.job==='civilian'&&r.arrived!==undefined&&zone(r)==='south-safe'){
     const visibleThreats=rows.filter(v=>isEnemy(v)&&!v.departed&&able(v.actor)&&visible(r,v)&&near(r,v,120));
     if(!r.further&&visibleThreats.length){
       r.further={start:r.xy.slice(),goal:[r.xy[0],r.xy[1]-120]};
       report('go-on',{id:r.id,start:r.further.start,goal:r.further.goal,seen:visibleThreats.map(v=>[v.id,range(r,v)])});
     }
     if(r.further&&r.xy[1]>r.further.goal[1]){
       const close=visibleThreats.some(v=>near(v,r,isGiant(v)?10:5));
       const before=r.xy.slice(),budget=r.moveBudget+(close?0:speed);
       npcMain(r,close?'Disengage':'Dash',close?'Disengage':'Dash',()=>({extraMovement:close?0:speed}));
       move(r,r.further.goal,budget,{disengage:close});
       report('retreat-step',{id:r.id,close,before,budget,after:r.xy.slice(),goal:r.further.goal});
       return true;
     }
   }
   const goal=r.destination??[-50,-250];""",
            ),
            (
                "if(i!==0||usedArea||streetMode==='same')",
                "if(i!==0||usedArea||streetMode==='same'||streetMode==='south')",
            ),
        ],
    )
    (target / "programs").mkdir(parents=True, exist_ok=True)
    return seal(target / "programs", files)


def cases(source, parent, root):
    root.mkdir(exist_ok=True, parents=True)
    runner = root / "watch.mjs"
    if not runner.exists():
        runner.write_text(observer())
    require(runner.read_text() == observer(), "changed observer")
    known = {}
    for q, folder, original, location in main.cases(source, parent, False):
        if folder not in known:
            known[folder] = edition(folder, root)
        out = known[folder]
        target = root / "results" / out.name / location.name
        yield q, out, original, target


def run(source, parent, root, n):
    require(not root.resolve().is_relative_to(ROOT) and 1 <= n <= 16, "external")
    jobs = []
    for q, folder, _, path in cases(source, parent, root):
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        args = {"input": q, "where": str(path), "policies": ["same", "south"]}
        cmd = [
            "node",
            "--v8-pool-size=1",
            str(root / "watch.mjs"),
            str(folder),
            "2A",
            json.dumps([args]),
        ]
        jobs.append(
            Job(
                digest(q),
                cmd,
                timeout=460,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    for i in range(0, len(jobs), 48):
        errors = []
        for t in run_jobs(jobs[i : i + 48], n):
            if t.error or t.timed_out or t.exitcode or t.stdout_truncated:
                errors.append(t.stderr.decode(errors="replace")[:1461])
        require(not errors, str(errors[:1]))
        print(min(i + 48, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
