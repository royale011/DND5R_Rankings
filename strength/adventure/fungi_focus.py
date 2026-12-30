"""Three paired B6 choices using one addressed combat stream per enemy and turn."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import seagrow_blackout as battle
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
MODES = ("order", "draw", "compare")


def edition(work, base, mode):
    require(mode in MODES, "unknown priority")
    files = opened(base)
    for name in ["outpost_gate.mjs", "target_draw.mjs", "fungi_aim.mjs"]:
        files["adventure/" + name] = (HERE / name).read_bytes()
    install(
        files,
        battle.TURNS,
        [
            (
                "import {recoveryClock,",
                "import {selection} from './fungi_aim.mjs';\nimport {face as shotFace} from './outpost_gate.mjs';\nimport {recoveryClock,",
            ),
            (
                "  function enemyTurn(",
                (HERE / "fungi_focus.js.inc")
                .read_text()
                .replace("@MODE@", mode)
                .replace("return face(seed,", "return shotFace(seed,")
                + "  function enemyTurn(",
            ),
            ("  function save(t,ability,dc){", "  function save(t,ability,dc,incomingFace=null){"),
            (
                "const face=automaticFailure?null:day.r.die(20);",
                "const face=automaticFailure?null:(incomingFace?incomingFace():day.r.die(20));",
            ),
            ("const face=day.r.die(6);r.charged", "const face=incoming(r,round,'recharge',0,6);r.charged"),
            (
                "        targets.push(fromPC(victim.i));downed=true;",
                """        const exposed=seen.filter(v=>v.down).map(v=>fromPC(v.i));
        targets.push(choose(r,round,'fallen',exposed,ids[victim.i]));downed=true;""",
            ),
            ("target:ids[victim.i],from:[...r.xy]", "target:targets[0].id,from:[...r.xy]"),
            (
                "    const t=targets[0];",
                "    let t=downed?targets[0]:choose(r,round,'approach',targets,targets[0].id);",
            ),
            (
                "    if(drake&&r.charged&&cone(r.xy,t.xy,t.xy)){",
                """    if(policyMode==='compare'&&drake&&r.charged)t=direction(r,round,t);
    if(drake&&r.charged&&cone(r.xy,t.xy,t.xy)){""",
            ),
            ("const raw=day.r.die(8);", "const raw=incoming(r,round,'breath',0,8);"),
            ("const roll=save(p,1,11);", "const roll=save(p,1,11,()=>incoming(r,round,'save',p.id,20));"),
            (
                "          if(day.party[t.i].dead)break;",
                """          if(policyMode==='compare'&&label==='Tail'&&!downed){
            const replacement=secondAttack(r,round,t);
            if(!replacement)break;
            t=replacement;
          }
          if(day.party[t.i].dead)break;
          need(near(t.xy,r.xy),'tail out of reach');
          const die=(n,j)=>incoming(r,round,label,j,n);
          const sum=(n,faces)=>Array.from({length:n},(_,i)=>die(faces,faces+'-'+i)).reduce((x,y)=>x+y,0);""",
            ),
            ("face=day.r.die(20),bonus=drake?", "face=die(20,0),bonus=drake?"),
            ("second=edge?day.r.die(20):null;", "second=edge?die(20,1):null;"),
            ("part(type,day.r.sum(n,4)+(drake?2:1))", "part(type,sum(n,4)+(drake?2:1))"),
            ("part('fire',day.r.sum(n,6))", "part('fire',sum(n,6))"),
            (
                "follow:()=>structuredClone({occurrences,falls,pauses})",
                "choicesMade:()=>structuredClone(eventsByEnemy),follow:()=>structuredClone({occurrences,falls,pauses})",
            ),
        ],
    )
    return seal(work, files)


def driver():
    text, sep, _ = (battle.HERE / "seagrow_blackout.mjs").read_text().partition("function run(index) {")
    require(bool(sep), "changed followup")
    text = text.replace(
        "function replay(index, aftermath, reroll)", "function replay(index, aftermath, reroll, mode)"
    )
    text = text.replace("drivers[key];", "drivers[mode+'-'+key];")
    text = text.replace(
        "  return result;",
        """  result.selection=t.referee.registry.choicesMade();
  result.breaths=events('Scalding Breath').map(x=>[x.actorId,x.detail.aim,x.detail.targets.length]);
  result.enemies=events('Multiattack').map(x=>x.detail.attacks.map(h=>h.id??h.target));
  return result;""",
    )
    return (
        text
        + """
const variants=['order','draw','compare'];
const summaries=[];
for(let i=part;i<records.length;i+=n){
  const sets={};
  try{
  for(const v of variants){
    const wait=replay(i,'wait',false,v);
    const fuel=wait.first===null?null:replay(i,'fuel',false,v);
    if(fuel && wait.prefix!==fuel.prefix){
      // The bite can drop the last active PC. The tail belongs to
      // the same turn, before the end-of-turn blackout record.
      assert.equal(v,'compare');
      const j=wait.selection.findIndex(e=>e.part==='down'&&e.keep===false&&
        fuel.selection.some(f=>f.part==='down'&&f.keep&&f.actor===e.actor&&f.round===e.round));
      assert.ok(j>=0);
      assert.deepEqual(wait.selection.slice(0,j),fuel.selection.slice(0,j));
    }
    sets[v]={wait,fuel};
  }
  }catch(e){throw Error('B6 case '+i+' '+e.stack);}
  summaries.push(sets);
}
writeFileSync(file,JSON.stringify(summaries),{flag:'wx'});
"""
    )


def run(source, work, n):
    require(
        not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (source, work)) and 1 <= n <= 16,
        "external and physical",
    )
    work.mkdir()
    spec = json.loads((source / "openings.json").read_bytes())
    from .seagrow_blackout_report import PATHS

    require(spec["paths"] == PATHS and spec["records"] == battle.inputs(), "unknown parent")
    paths = {
        mode + "-" + k: edition(work, source / p, mode).name
        for mode in MODES
        for k, p in spec["paths"].items()
    }
    cases = spec["records"]
    (work / "openings.json").write_bytes(encode({"paths": paths, "records": cases}))
    (work / "driver.mjs").write_text(driver())
    tasks = [
        Job(
            str(i),
            ["node", "--v8-pool-size=1", str(work / "driver.mjs"), str(work), str(i), str(n)],
            timeout=3600,
            env={"UV_THREADPOOL_SIZE": "1"},
        )
        for i in range(n)
    ]
    for job in run_jobs(tasks, n):
        require(
            not job.exitcode and not job.error and not job.timed_out,
            job.stderr.decode(errors="replace")[-1300:],
        )
    for name in paths.values():
        verify_bundle(work / name, name)
    print(len(cases), digest(paths))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
