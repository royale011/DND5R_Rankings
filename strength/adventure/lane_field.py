"""Regress the original doors and evacuation. Keep the historical packets intact."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import field_edition_choices as source
from . import field_window
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .stone_days import NODE, jobs
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
GRIDS = {"1E": ("continuous",), "2A": ("square", "alternating")}


def modify(files, site, mode):
    arena = "adventure/" + ("mountain_turns" if site == "1E" else "giants_turns") + ".mjs"
    for f in ("lane_rules.mjs", "lane_road.mjs"):
        files["adventure/" + f] = (HERE / f).read_bytes()
    files[arena] = b"import * as gate from './lane_road.mjs';\n" + files[arena]
    if site == "1E":
        install(
            files,
            arena,
            [
                (
                    "if(distance(r.point,oldPoint)<=5+1e-8&&distance(r.point,newPoint)>5+1e-8&&npcSees(r,i,x)){",
                    "if(gate.cross([distance(r.point,oldPoint),distance(r.point,newPoint),5+1e-8,npcSees(r,i,x),r.id,ids[i]])){",
                ),
                (
                    "    if(able(a))movePC(i,choice.goal,budget);",
                    """    if(able(a)){
      const trace=[];
      let remaining=budget;
      const sign=Math.sign(choice.goal-pc[i]);
      for(let x=pc[i];Math.abs(x-choice.goal)>1e-8;){
        const nx=x+sign*Math.min(0.5,Math.abs(choice.goal-x));
        if(!door.open&&((x<90&&nx>87.5)||(x>=90&&nx<92.5)))break;
        const pair=[point(x,lanes[i]),point(nx,lanes[i])];
        const cost=distance(...pair);
        if(cost>remaining+1e-8)break;
        trace.push(pair);remaining-=cost;x=nx;
      }
      const withdraw=a.bonus&&!choice.bonus&&gate.forecast(v,trace,pc[i],budget);
      if(withdraw){
        need(a.p.cls==='Rogue'&&a.p.level>=2,'unearned bonus');
        a.bonus=false;
        record({action:'Cunning Action: Disengage',id:ids[i],bonus:1,sourceRef:ref('Cunning Action')});
        gate.record({kind:'withdraw',id:ids[i],cost:1});
      }
      movePC(i,choice.goal,budget,!!withdraw);
    }""",
                ),
            ],
        )
        return
    alt = mode == "alternating"
    install(
        files,
        arena,
        [
            (
                "let selected=endpoints[0];",
                """let selected=gate.prefer(r,endpoints,bodies().filter(e=>known.has(e.id)&&hostile(r,e)&&able(e.actor)&&!e.departed),range,hostileReach,disengage);""",
            ),
            (
                "if(!near(r,enemy,hostileReach(enemy))||near(future,enemy,hostileReach(enemy))||!visible(enemy,r))continue;",
                "if(!gate.cross([range(r,enemy),range(future,enemy),hostileReach(enemy)+1e-8,visible(enemy,r),enemy.id,r.id]))continue;",
            ),
            (
                "  const first={p:at,cost:0,parent:null},queue=[first],visited=new Map([[at.join(','),first]])",
                """  const alt="""
                + str(alt).lower()
                + """;
  const carries=frame.lanes??=new Map();
  const phase=carries.get(r.id)??0;
  const diag=(a,b)=>a[0]!==b[0]&&a[1]!==b[1];
  const keyOf=(p,n)=>p.join(',')+'/'+(alt?n%2:0);
  const first={p:at,cost:0,parent:null,phase},queue=[first],visited=new Map([[keyOf(at,phase),first]])""",
            ),
            ("visited.get(node.p.join(','))", "visited.get(keyOf(node.p,node.phase))"),
            (
                "const stepCost=5+(q.contacts.some",
                "const extra=alt&&node.phase&&diag(node.p,p)?5:0;const stepCost=5+extra+(q.contacts.some",
            ),
            (
                "const key=p.join(','),old=visited.get(key);",
                "const pass=alt?(node.phase+Number(diag(node.p,p)))%2:0;const key=keyOf(p,pass),old=visited.get(key);",
            ),
            (
                "const next={p,cost,stepCost,parent:node}",
                "const next={p,cost,stepCost,parent:node,phase:pass,extra}",
            ),
            (
                "way.unshift({p:selected.p,cost:selected.stepCost})",
                "way.unshift({p:selected.p,cost:selected.stepCost,extra:selected.extra,phase:selected.phase})",
            ),
            ("let cost=terrainCost(actual.contacts);", "let cost=terrainCost(actual.contacts)+q.extra;"),
            (
                "exitCost+=terrainCost(visibleStep.contacts);",
                "exitCost+=terrainCost(visibleStep.contacts)+way[j].extra;",
            ),
            ("cost=terrainCost(actual.contacts);", "cost=terrainCost(actual.contacts)+q.extra;"),
            ("actualPath.push([...q.p]);", "carries.set(r.id,q.phase);actualPath.push([...q.p]);"),
            (
                "  note({action:'movement-budget',id:r.id,from:old,to:[...r.xy],feet:walked",
                """  gate.record({kind:'path',id:r.id,old,phase,path:actualPath,steps:stepCosts,spent,budget,disengage});
  note({action:'movement-budget',id:r.id,from:old,to:[...r.xy],feet:walked""",
            ),
        ],
    )
    if alt:
        install(
            files,
            "adventure/giants_geometry.mjs",
            [
                (
                    "return Math.max(0,Math.abs(a.xy[0]-b.xy[0])-(a.width+b.width)/2,Math.abs(a.xy[1]-b.xy[1])-(a.width+b.width)/2)+5;",
                    """const h=[0,1].map(i=>5+Math.max(0,Math.abs(a.xy[i]-b.xy[i])-(a.width+b.width)/2));
 return Math.max(...h)+5*Math.floor(Math.min(...h)/10);""",
                ),
                (
                    "return Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));",
                    "const x=Math.abs(a[0]-b[0]),y=Math.abs(a[1]-b[1]);return Math.max(x,y)+5*Math.floor(Math.min(x,y)/10);",
                ),
            ],
        )


def edition(parent, out, site, mode):
    files = opened(parent)
    modify(files, site, mode)
    script = (HERE / "field_compare.mjs").read_text()
    if site == "2A":
        require(script.count("const a=x.objectives;") == 1, "unverified field check")
        script = script.replace(
            "const a=x.objectives;",
            """const a=x.objectives;
      gate.record({kind:'ending',now:x.at,phase:a.fragment.phase,round:x.state.round,
        material:x.coverage.material.map(z=>z.reason),safe:a.civilians.arrivedAlive.length,
        dead:x.state.pcs.filter(t=>t.dead).length,done:x.state.done});""",
        )
        install(
            files,
            "adventure/giants_turns.mjs",
            [
                (
                    "enemy.react=false;strike(enemy,r,{opportunity:true});",
                    "enemy.react=false;gate.record({kind:'strike',walker:r.id,enemy:enemy.id,at:frame.now});strike(enemy,r,{opportunity:true});",
                )
            ],
        )
    first = script.index("const [a,b,rec]")
    files["adventure/lane_field.mjs"] = (
        script[:first]
        + """import {gzipSync} from 'node:zlib';
const play=await open(child),rec=await import('./field_picker.mjs'),gate=await import('./lane_road.mjs');
for(const q of JSON.parse(requests)){
    gate.start(parent);
    const {result,rolls}=rec.during(q.seed,site,()=>play(q));
    console.log(JSON.stringify(gzipSync(JSON.stringify({q,result,rolls,events:gate.flush()})).toString('base64')));
}"""
    ).encode()
    out.mkdir(exist_ok=True)
    return seal(out, files)


def run(work, source_dir, n, sites):
    require(1 <= n <= 16 and not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    work.mkdir(exist_ok=True)
    for site in sites or GRIDS:
        original = load(source_dir, site)
        parent = source_dir / source.CONFIG[site][0] / original["program"]
        verify_bundle(parent, parent.name)
        qs = list(field_window.cases(site))
        for mode in GRIDS[site]:
            p = edition(parent, work / "fields", site, mode)
            for branch in ("preserve", "choice"):
                home = p / "adventure"
                rows = jobs([*NODE, str(home / "lane_field.mjs"), site, branch, str(home)], qs, n, 1)
                rows = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in rows]
                if branch == "preserve" and mode != "alternating":
                    require(
                        all(
                            a["result"] == b["result"] and a["rolls"] == b["rolls"]
                            for a, b in zip(rows, original["rows"], strict=True)
                        ),
                        "drift",
                    )
                record(work, site + "-" + mode + "-" + branch, {"program": p.name, "rows": rows})
                print(site, mode, branch, len(rows), digest(rows), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
