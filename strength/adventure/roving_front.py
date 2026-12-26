"""Test keeping the main action on the crossing turn. No changes to the approach."""

import sys
from pathlib import Path

from . import handoff_door, roving
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

PARENT = "99315cd880328009de2aa69b3872110cb6f95e81f1f199e4ab76b3eaefa0b3c5"


def files_at(parent):
    require(parent.name == PARENT, "wrong patrol")
    files = opened(parent)
    f = "doomvault_approach.mjs"
    change(
        files,
        f,
        [
            (
                "  const keys=[];",
                """  // 15 ft beyond the near defenders, 25 ft from the landing.
  // This is a spell centre, never a movement destination.
  loc('line33','33',A,[15,0,0]);
  function openLane(id){
    return visit&&w.proposal.aim&&at(id)==='g33-rim'&&
      visibleTargets(id).some(g=>able(g)&&at(g)==='area33')&&
      intruders.every(g=>area(g)!=='33'||visible(id,g)&&pointDist(coords(g),place('line33').xyz)>20);
  }
  const keys=[];""",
            ),
            (
                "[...ids.map(at),...(area(id)==='35'",
                "[...ids.map(at),...(openLane(id)&&range>=25?['line33']:[]),...(area(id)==='35'",
            ),
            (
                "apply(ctx,{payload}){bell(ctx.actorId,'spell');applyHits(payload.hits);}",
                """apply(ctx,{payload}){
        if(ctx.attempt.target==='line33'){
          const distTo=id=>pointDist(coords(id),place('line33').xyz);
          note('blast',{actor:ctx.actorId,rank:ctx.attempt.rank,range:distTo(ctx.actorId),
             targets:payload.hits.map(h=>[h.id,distTo(h.id),h.amount]),
             friendly:intruders.filter(i=>area(i)==='33').map(i=>[i,distTo(i)])});
        }
        bell(ctx.actorId,'spell');applyHits(payload.hits);
      }""",
            ),
        ],
    )
    p = "doomvault_approach_policy.mjs"
    raw = files[p].decode()
    at = raw.index("function fight(")
    begin = raw.index("    for(const id of party)p.turn(id,v=>{", at)
    end = raw.index("    });\n    if(!clear())p.waitRound();", begin)
    turn = (
        raw[begin:]
        .split("\n", 1)[1]
        .split("    });\n    if(!clear())p.waitRound();", 1)[0]
    )
    turn = turn.replace(
        "      if(fire)return fire;",
        """      if(fire)return fire;
      if(seen.filter(t=>t.at==='area33').length>=2){
        const offset=a.filter(d=>is('cast-fireball',{target:'line33',route:'slot'})(d)&&d.rank<5)
          .sort((a,b)=>b.rank-a.rank)[0];
        if(offset)return offset;
      }""",
    )
    change(
        files,
        p,
        [
            (
                raw[begin:end]
                + """    });
    if(!clear())p.waitRound();""",
                """    for(const id of (returning?others:party))p.turn(id,v=>respond(id,v,enemies));
    if(!returning&&!clear())p.waitRound();""",
            ),
            (
                "function fight(p,{rounds=8,evade=[]}={}){",
                "function respond(id,v,enemies){\n"
                + turn
                + "}\nfunction fight(p,{rounds=8,evade=[],returning=false}={}){",
            ),
            (
                """  if(!portal||!living.every(id=>moved(p,id,'cross-black',{gate:'g31',portal},'g33-rim')))return false;
  if(living.some(id=>p.view(id).visible.enemies.some(e=>!e.down))&&!fight(p,{rounds:16}))return false;""",
                """  if(!portal)return false;
  const current=v=>v.visible.enemies.filter(e=>!e.down);
  for(const id of living){
    p.turn(id,v=>{
      if(v.visible.at==='g31-rim')return v.attempts.find(is('cross-black',{gate:'g31',portal}))??null;
      if(v.visible.at!=='g33-rim')return null;
      if(current(v).length)return respond(id,v,current);
      if(v.visible.hearsMovement)return v.attempts.find(is('2e-dodge'))??null;
      return null;
    });
    if(where(p,id)!=='g33-rim')return false;
  }
  if(living.some(id=>current(p.view(id)).length)){
    if(!fight(p,{rounds:16,returning:true}))return false;
  }""",
            ),
        ],
    )
    return files


def driver():
    s = roving.driver()
    require(
        s.count("proposal:{detail:") == 1 and s.count("return {q,boundary,") == 1,
        "controller changed",
    )
    return s.replace("proposal:{detail:", "proposal:{aim:q.aim,detail:").replace(
        "return {q,boundary,",
        """const from=boundary[0]?.at;
 const actions=audit.filter(e=>e.type==='completion'&&e.at>=from&&[W,A,C,'rogue'].includes(e.actorId)).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??e.declaration?.target??null]);
 const blasts=r.history.filter(e=>e.kind==='blast');
 return {q,actions,blasts,boundary,""",
    )


def cases(rows):
    for x in roving.cases(rows):
        yield x | dict(aim=False)
        if x["dispatch"] == "entrance" or x["detail"]["type"] != "Wight":
            yield x | dict(aim=True)


def build(root):
    return seal(root / "vault", files_at(roving.build(root)))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name)
    handoff_door.execute(
        root, int(sys.argv[2]), code, driver(), "response", cases(roving.sources())
    )
