"""Replay the two existing doors at the side of the foyer and the printed pantry stairs."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import handoff_cask, road_drivers, road_probe
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

PROFILE = "583ed30171173a6cb6f42f99e23107e1d2a5d6eeb5e18a6df0a119a60c1a5681"
TURN = "adventure/steading_turns.mjs"
GEOMETRY = "adventure/steading_geometry.mjs"
CASES = ("east", "west", "roll", "pass", "watch", "open")


def variant(root):
    original = handoff_cask.build(root, "probe")
    require(original.name == PROFILE, "unexpected prelude")
    files = opened(original)
    change(
        files,
        GEOMETRY,
        [
            (
                " hallSouth:point",
                """
 pantry:point(-150,235),pantryTop:point(-180,195),
 landing:point(-105,195,-30),stairWall:point(-105,205,-30),leverRoom:point(-115,205,-30),
 spyhole:point(-135,205,-30),falseHoard:point(-135,215,-30),portWest:point(-135,255,-30),
 hallSouth:point""",
            ),
            (
                " const stair=[",
                """
 // The old store is U18. No path crosses the storeroom/pantry wall.
 // These are project measurements in the existing continuous coordinate system.
 const through=(a,b,path,gate=null)=>{
   edges.push({a,b,id:a+'>'+b,width:gate?7:10,gate,points:path,
     length:path.slice(1).reduce((d,q,j)=>d+distance(path[j],q),0),enclosed:true});
 };
 if(process.env.D33_APPROACH!=='east'){
   through('store','pantry',[pts.store,pts.pantry],'pantry-door');
   through('pantry','pantryTop',[pts.pantry,point(-150,205),point(-180,205),pts.pantryTop]);
   through('pantryTop','landing',[pts.pantryTop,point(-125,195,-30),pts.landing]);
   through('landing','stairWall',[pts.landing,pts.stairWall]);
   through('stairWall','leverRoom',[pts.stairWall,pts.leverRoom],'d32-a');
   through('leverRoom','spyhole',[pts.leverRoom,pts.spyhole]);
   through('spyhole','falseHoard',[pts.spyhole,pts.falseHoard],'d32-b');
   through('falseHoard','portWest',[pts.falseHoard,pts.portWest]);
   through('portWest','lowerNorth',[pts.portWest,pts.lowerNorth]);
 }
 const stair=[""",
            ),
        ],
    )
    change(
        files,
        TURN,
        [
            (
                "floor=a.p.floor[skill]??1,total=",
                """floor=(r.id==='rogue'&&skill==='Perception'&&dc===20&&
     ['stairWall','spyhole','secretDoorWest'].includes(r.node)&&process.env.D33_APPROACH==='roll')?1:(a.p.floor[skill]??1),total=""",
            ),
            (
                "!['u10-secret','d33-secret'].includes(e.gate)",
                "!['u10-secret','d33-secret','d32-a','d32-b'].includes(e.gate)",
            ),
            (
                "['foyer-east-door','front-gate'].includes(key)",
                "['foyer-east-door','front-gate','foyer-west-door'].includes(key)",
            ),
            (
                "function nodeArea(n){",
                """function nodeArea(n){
   if(['pantry','pantryTop'].includes(n))return 'service';
   if(['landing','stairWall','leverRoom','spyhole','falseHoard','portWest'].includes(n))return 'secret';""",
            ),
            (
                " const corridor=['gateIn'",
                """ const passage=process.env.D33_APPROACH;
 need(['east','west','pass','watch','roll','open'].includes(passage),'unregistered route');
 const corridor=passage!=='east'?['gateIn','frontWest','service','store','pantry','pantryTop',
   'landing','stairWall','leverRoom','spyhole','falseHoard','portWest',
   'lowerNorth','secretDoorWest','secretDoorEast','pitWest']:['gateIn'""",
            ),
            (
                "  if(node==='dining'&&!k.search",
                """  if(passage!=='east'&&['stairWall','spyhole'].includes(node)){
    const key=node==='stairWall'?'d32-a':'d32-b';
    if(!doors.get(key).open&&!doors.get(key).revealed){
       list.push({kind:'examine-landing',label:node==='stairWall'?'查看楼梯边的墙':'检查带窥孔一侧的墙'});return list;
    }
  }
  if(node==='dining'&&!k.search""",
            ),
            (
                "  if(choice.kind==='inspect-hide'){",
                """  if(choice.kind==='examine-landing'){
   const key=r.node==='stairWall'?'d32-a':'d32-b';
   need(['stairWall','spyhole'].includes(r.node)&&!k.search.has(key)&&!doors.get(key).revealed,'duplicate search');
   if(key==='d32-a'&&passage==='pass'){abandon(r,'no search here');return true;}
   own(r,'check stonework',ref('Dungeon Level: General Features'),()=>{
     const q=check(r,'Perception',20);
     k.search.add(key);
     if(q.passed)doors.get(key).revealed=true;
     else abandon(r,'no door seen');
     return {key,point:r.xy,...q};
   });return true;
  }
  if(choice.kind==='inspect-hide'){""",
            ),
            (
                "if(['secret','treasure','dining','gallery','foyer'].includes(r.area))",
                "if(['secret','treasure','dining','gallery','foyer','service'].includes(r.area))",
            ),
            (
                "   const target=choice.handle;",
                """   const target=choice.handle;
   if(passage!=='east'&&r.node==='service'){
     const inbound=target!=='camp', key=inbound?'enter':'leave';
     r.sideCrossings??=new Set();
     if(!r.sideCrossings.has(key)){
       r.sideCrossings.add(key);
       note({action:'workroom',id:r.id,key,hidden:r.hidden,magic:invisible(r),point:r.xy});
       if(!invisible(r)&&(passage==='watch'||r.hidden===null)){
         missing('A visible worker could intervene in the service corridor');
         r.stoppedAtKitchen=true;
         return true;
       }
     }
   }
   if(r.stoppedAtKitchen)return true;
   if(passage!=='east'&&r.node==='falseHoard'&&target!=='camp'&&!r.westCache){
     r.westCache=true;
     note({action:'false vault',id:r.id,point:r.xy,approachChests:passage==='open'});
     if(passage==='open'){
       missing('Inspect western chests: approach, trap and manticores need a separate encounter');
       r.stoppedAtKitchen=true;return true;
     }
   }""",
            ),
        ],
    )
    return seal(root / "units", files)


def driver(root):
    code = road_drivers.driver("field")
    needle = "const examination={time:reg.visit.read(),track,travel,"
    require(code.count(needle) == 1, "observer")
    code = code.replace(
        needle,
        """
const trail=history.filter(e=>e.at>=10230&&['rogue','warlock'].includes(e.id)&&['workroom','check stonework','false vault','open-door','end-search','Search wall','Hide','returned-empty','describe route','found-without-crossing','Search floor','Study barrel image'].includes(e.action));
const examination={time:reg.visit.read(),trail,track,travel,""",
    )
    # Keep the entire trace even when its JSON exceeds the worker's stdout budget.
    code = "import {gzipSync} from 'node:zlib';\n" + code.replace(
        "console.log(JSON.stringify({spec,",
        "process.stdout.write(gzipSync(JSON.stringify({spec,",
    ).replace("treatment,rankEligible:false}));", "treatment,rankEligible:false})));")
    require(code.count("process.stdout.write(gzipSync(") == 1, "compressed output")
    p = root / "west.mjs"
    if not p.exists():
        p.write_text(code)
    require(p.read_text() == code, "observer drift")
    return p


def evaluate(root, n, kinds=CASES, seeds=None):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    root.mkdir(exist_ok=True)
    p = variant(root)
    print(p.name, flush=True)
    runner = driver(root)
    plans = {}
    for case in road_probe.subjects("probe"):
        for policy in kinds:
            if policy in ("pass", "watch", "open") and case["q"]["seed"] != 27122301:
                continue
            if seeds and case["q"]["seed"] not in seeds:
                continue
            token = (
                policy
                + "-"
                + str(case["q"]["seed"])
                + "-"
                + case["q"]["scenario"]["variant"]
            )
            require(token not in plans and policy in CASES, "unknown condition")
            plans[token] = Job(
                token,
                ["node", "--v8-pool-size=1", str(runner), str(p), json.dumps(case)],
                env={
                    "D33_APPROACH": policy,
                    "D33_LATCH": "ordinary",
                    "UV_THREADPOOL_SIZE": "1",
                    "CONTACT_CONTROL": "continue",
                },
                timeout=630,
            )
    failures = []
    for r in run_jobs(list(plans.values()), n):
        if r.error or r.exitcode or r.stdout_truncated:
            failures.append(
                (
                    r.key,
                    r.exitcode,
                    r.error,
                    r.stdout_truncated,
                    r.stderr.decode()[-735:],
                )
            )
            continue
        dest = root / (r.key + ".json")
        raw = encode(json.loads(gzip.decompress(r.stdout)))
        if not dest.exists():
            dest.write_bytes(raw)
        require(dest.read_bytes() == raw, "drift")
    require(not failures, str(failures[:2]))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]), int(sys.argv[2]))
