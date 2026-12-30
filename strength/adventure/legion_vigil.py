"""Search the room where companions fell. Stop at a real threat or a new encounter clock."""

import json
import sys
from pathlib import Path

from . import legion_court as parent
from . import legion_field as field
from . import legion_stock as stock
from . import roving
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "2b70ca920c03574537f1dfb3fd2038fe817788dfe69d3d880eeb0b407c55abac"


def build(root):
    code = parent.build(root)
    require(code.name == PARENT, "changed court")
    f = opened(code)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  adapters.push(mutation('read-quarter'",
                """  const casualties=id=>pcIds.filter(g=>g!==id&&at(g)===at(id)&&body(g).hp===0);
  ordinary('check-court',ref('Help'),o=>o.actorId==='wizard'&&at(o.actorId)==='area32'&&
    channel(o.actorId,'main')?casualties(o.actorId).map(target=>({target})):[],ctx=>yes([],{}),ctx=>{
      const id=ctx.attempt.target,a=body(id);
      notes('examined-ally',{actor:ctx.actorId,target:id,point:at(id),stable:a.stable,dead:a.dead,hp:a.hp});
      full.found(id,a.dead?'lost':a.hp?'awake':a.stable?'stable':'urgent');
    });
  adapters.push(mutation('read-quarter'""",
            ),
            (
                "if(a.stable&&!lifeRecovery.has(id)){",
                """if(a.stable&&!lifeRecovery.has(id)){
          if(id==='kelson'&&full&&!full.view('kelson').laboratoryCeasefire)continue;""",
            ),
            # No automatic rest, no knowledge of the next event, no crossing over a
            # new alert without dealing with the occasion first.
            (
                "    rest:ids=>{rest(ids);",
                """    keepWatch:()=>{
      need(at('wizard')==='area32'&&able('wizard')&&!full.view('wizard').enemies.some(e=>!e.down),'unsafe');
      const before=clock(),canHeal=able('cleric');
      while(clock()<before+14400&&bookAlert===0&&
        (!proposal.assist||canHeal||!able('cleric'))&&
        full.view('wizard').seenCasualties.some(x=>x[1]==='stable')&&
        !full.view('wizard').enemies.some(e=>!e.down)){
          advance(Math.min(clock()+6,horizon));
          if(clock()>=horizon)break;
      }
      notes('guarded-wait',{since:before,point:at('wizard'),book:bookAlert});
      return bookAlert===0;
    },
    rest:ids=>{rest(ids);""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "  function view(id){return {",
                """  const checked=new Map();
  function found(id,status){checked.set(id,status);}
  function view(id){return {
    seenCasualties:id==='wizard'?[...checked].filter(([g])=>same(id,g)).map(([g,s])=>[g,able(g)?'awake':s]):[],""",
            ),
            ("const thisApproach={keys,", "const thisApproach={found,keys,"),
            (
                "return target==='kelson'&&able('kelson')&&(cooperating()||flight||body('phaia').dead)&&session().audit().some(e=>\n      e.type==='completion'&&e.adapterId==='cast-healing-word'&&e.information?.some(i=>i.target==='kelson'));",
                """return target==='kelson'&&able('kelson')&&(cooperating()||flight||body('phaia').dead);""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "  if(!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'})))return 'Kelson';",
                """  // The turn that failed to reach the patient is still spent.
  const ok=chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'}));
  if(!ok||!arrived){
    const id='wizard',view=()=>p.view(id);
    if(!view().visible.laboratoryCeasefire||view().visible.enemies.some(e=>!e.down))return 'unsafe rescue';
    if(!march(p,['area31','area32'],[id]))return 'cannot return';
    if(view().visible.enemies.some(e=>!e.down))return 'contested';
    const down=view().visible.people.filter(e=>party.includes(e.id)&&!e.conscious);
    if(!down.length)return 'missing party';
    for(const x of down)if(!select(p,id,'check-court',{target:x.id}))return 'assessment';
    const known=()=>view().visible.seenCasualties;
    if(known().some(([g,s])=>s==='urgent'))return 'urgent';
    if(known().some(([g,s])=>s==='lost')){
      // This opens the previously used communication channel only. It cannot
      // grant a retrieval, a resurrection or a new party member.
      if(view().visible.enemies.some(e=>!e.down)||!view().visible.held.includes(key)||
         !walkTo(p,id,'stone32')||!select(p,id,'contact-stone'))return 'unavailable';
      return 'requested';
    }
    if(!p.keepWatch())return 'new alert';
    if(known().some(([g,s])=>s==='stable')&&known().some(([g,s])=>g==='cleric'&&s==='awake')){
      for(const [g,s]of known()){
        if(s!=='stable')continue;
        if(!chooseOne(p,'cleric',d=>p.view('cleric').visible.people.some(x=>x.id===g&&!x.conscious)&&
          is('cast-healing-word',{target:g,route:'slot'})(d)))break;
      }
      if(known().some(([g,s])=>s==='stable')&&!p.keepWatch())return 'new alert';
    }
    if(known().some(([g,s])=>s!=='awake'))return 'unsafe wait';
    if(!march(p,['area32','area31'],[id,...down.map(e=>e.id)]))return 'regroup';
    const awake=()=>view().visible.people.some(e=>e.id==='kelson'&&e.conscious);
    if(!awake())chooseOne(p,'cleric',d=>p.view('cleric').visible.people.some(x=>x.id==='kelson'&&!x.conscious)&&
      is('cast-healing-word',{target:'kelson',route:'slot'})(d));
    if(!awake()||!view().visible.laboratoryCeasefire)return 'patient unavailable';
    if(!select(p,id,'interview',{target:'kelson'})||!heard(view(),'kelson'))return 'missing account';
    return 'account received';
  }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        parent.driver()
        .replace("proposal:{aim:", "proposal:{assist:q.assist,aim:")
        .replace(
            "return {q,court,",
            """const vigil=r.history.filter(e=>['examined-ally','stable-recovery','guarded-wait'].includes(e.kind));
 const examinations=audit.filter(e=>e.type==='completion'&&['check-court','interview'].includes(e.adapterId)).map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.target,e.channel]);
 const calls=r.communication.filter(e=>e.method==='contact-stone');
 return {q,calls,vigil,examinations,court,""",
        )
    )


def initial(rows, get):
    for k, b in sorted(rows.items()):
        if k[0] == "post" and b["stop"] in ("Kelson", "laboratory companions"):
            detail = {
                "people": [],
                "kind": "unbound",
                "rule": "vacant",
                "formation": "standard",
            }
            yield stock.refill(
                field.adapt(
                    b["q"]
                    | {
                        "lag": 3600,
                        "dispatch": "post",
                        "detail": detail,
                        "aim": True,
                        "recovery": "retry",
                    },
                    "ending",
                )
            )
    for q in parent.cases(rows):
        v = get(q)
        require(
            v["q"] == q
            and v["code"] == PARENT
            and v["driver"] == digest(parent.driver()),
            "wrong court prefix",
        )
        if v["stop"] in ("Kelson", "laboratory companions"):
            yield q


def requests(rows, get):
    for q in initial(rows, get):
        for aid in (False, True):
            yield q | {"assist": aid}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    parent.gate.handoff_door.execute(
        root,
        int(sys.argv[2]),
        code,
        driver(),
        "vigil",
        requests(
            roving.sources(),
            lambda q: json.loads(
                (root / "longer" / (digest(q) + ".json")).read_bytes()
            ),
        ),
    )
