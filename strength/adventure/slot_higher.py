"""Triboar: count actual IO quotes. Only Magic Missile gets an upper-rank trial."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import slot_trials as st
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest

OPTIONS = ("regular", "first", "both")


def patch(files):
    install(
        files,
        "adventure/giants_turns.mjs",
        [
            (
                "const allocation=resourceDecisions(),excavation=[];",
                """const allocation=resourceDecisions(),excavation=[],offers=[];
 const priority=process.env.STREET_ORDER;
 need(['regular','first','both'].includes(priority),'no declared order');
 let highUses=0;""",
            ),
            (
                "({...allocation.ledger(),excavation})",
                "({...allocation.ledger(),excavation,offers})",
            ),
            (
                "function cast(i,name){const family=",
                "function cast(i,name,minimum=0){const family=",
            ),
            (
                "q=a.can(name,0,{adventureFamily:family});",
                "q=a.can(name,minimum,{adventureFamily:family});",
            ),
            (
                "  if(name==='Magic Missile'){\n    // Only substitute",
                """  let minimum=0;
  if(name==='Magic Missile'){
    // Only substitute""",
            ),
            (
                "    name=allocation.attempt(a,{actor:pc.id,",
                """    const offer=(spell,level)=>a.can(spell,level,{adventureFamily:'slot',material:true})?.[1]??0;
    const top=offer(name,3),fire=offer('Fireball',3),pattern=offer('Hypnotic Pattern',3);
    const web=distance<=60?offer('Web',2):0;
    // The enemy is visible and is already the authorized attack target.
    // Never use its hidden HP, loot clock, stat block or an unseen point.
    if(mark.kind==='Fire Giant'&&top===3&&(priority==='both'||priority==='first'&&!highUses)){
      minimum=3;highUses++;
    }
    offers.push({at:frame.now,round:frame.boundary.round,target:id,giant:mark.kind==='Fire Giant',
       top,fire,pattern,web,free:gear.free(pc.id),distance,slots:a.slots.slice(),minimum});
    name=allocation.attempt(a,{actor:pc.id,""",
            ),
            ("const rank=w?0:cast(i,name);", "const rank=w?0:cast(i,name,minimum);"),
            (
                "const darts=Array.from({length:rank+2},()=>d.die(4)+1);damage(r,",
                """const darts=Array.from({length:rank+2},()=>d.die(4)+1);
    Object.assign(offers.at(-1),{darts,rank});damage(r,""",
            ),
        ],
    )


def build(root):
    base = root / "repaired" / "engines" / "2A"
    codes = json.loads((base / "manifest.json").read_bytes())
    dest = root / "higher"
    dest.mkdir(exist_ok=True)
    out = {}
    for tag, (_, pin) in codes.items():
        files = opened(base / pin)
        patch(files)
        out[tag] = seal(dest, files).name
    return out


def observer():
    source = st.driver().decode().split("// One immutable case")[0]
    return (
        source
        + """
process.env.ADVENTURE_RESERVE='spend';
for (const {where,...q} of JSON.parse(raw)){
  const plays={};
  for(const option of ['regular','first','both']){
    process.env.STREET_ORDER=option;
    plays[option]=await town(q);
  }
  writeFileSync(where,gzipSync(JSON.stringify({input:q,plays,edition:folder.split('/').at(-1),rankEligible:false}),{level:2}),{flag:'wx'});
}
"""
    )


def launch(root, n, pilot):
    require(
        not root.resolve().is_relative_to(st.ROOT.resolve()) and 1 <= n <= 16,
        "external only",
    )
    paths = build(root)
    dest = root / "higher"
    script = dest / "priority.mjs"
    if not script.exists():
        script.write_text(observer())
    require(script.read_text() == observer(), "stale priority")

    def run(q):
        section = st.actor(q)
        name = dest / (digest(q) + ".gz")
        if name.exists():
            require(st.readout(dest, q)["edition"] == paths[section], "stale trial")
            return
        path = Path(str(name) + ".raw")
        result = subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                str(script),
                str(dest / paths[section]),
                "2A",
                json.dumps([dict(q, where=str(path))]),
            ],
            timeout=450,
            env=os.environ
            | {
                "DRAW_RULE": "separate",
                "DRAW_CHECK": "clean",
                "UV_THREADPOOL_SIZE": "1",
            },
            check=False,
            capture_output=True,
        )
        if result.returncode:
            raise ValueError((q, result.stderr.decode()[:1200]))
        path.rename(name)

    with ThreadPoolExecutor(max_workers=n) as pool:
        jobs = [pool.submit(run, q) for q in st.queries("2A", pilot)]
        for i, job in enumerate(jobs, 1):
            try:
                job.result()
            except Exception:
                for f in jobs:
                    f.cancel()
                raise
            if i % 16 == 0:
                print("verified", i, flush=True)
    print("completed", len(jobs), flush=True)


if __name__ == "__main__":
    launch(Path(sys.argv[1]), int(sys.argv[2]), "pilot" in sys.argv)
