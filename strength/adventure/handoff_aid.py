"""2E. Recover in the approach on the acting character's own clock.

Partial replays only. A stopped route does not imply a dead party.
"""

import sys
from pathlib import Path

from . import handoff_arm as arm
from . import handoff_door as door
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def first_aid(files):
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  const collapse=new Map();",
                (HERE / "barracks_life.js.inc").read_text(),
            ),
            (
                "      full?.afterHit(h);",
                """      full?.afterHit(h);
      if(pcIds.includes(h.id)&&a.hp===0&&!a.dead&&(before.hp>0||before.stable&&!a.stable)){
         // The gate-specific action below replaces this marker for a self-inflicted hit.
         lifeRecovery.delete(h.id);collapse.delete(h.id);
         const next=Math.max(clock(),turns.nextOwnTurnAt(h.id),slotSpent.get(h.id)??0);
         awaiting.set(h.id,next);
         notes('fallen',{actor:h.id,next,point:at(h.id),before,after:health(h.id)});
      }""",
            ),
            (
                "        collapse.set(ctx.actorId,clock());",
                "        awaiting.delete(ctx.actorId);collapse.set(ctx.actorId,clock());",
            ),
            (
                "lifeRecovery.delete(id);deathDue.delete(id);",
                "lifeRecovery.delete(id);deathDue.delete(id);awaiting.delete(id);collapse.delete(id);",
            ),
            (
                "      if(d.event==='gate-save'){",
                """      if(d.event==='approach-save'){
        const id=d.actor,a=body(id);
        need(awaiting.get(id)===clock(),'missing casualty turn');
        awaiting.delete(id);
        if(a.hp>0||a.dead||a.stable)return;
        const before=health(id);
        a.deathSave(lane('save-at-zero',id));
        if(!a.dead&&!a.hp&&!a.stable)awaiting.set(id,clock()+6);
        if(!a.hp)slotSpent.set(id,clock()+6);
        notes('approach-save',{actor:id,before,after:health(id)});
        return;
      }
      if(d.event==='gate-save'){""",
            ),
            ("a.deathSave(dice);", "a.deathSave(lane('gate-life',d.actor));"),
            (
                "        }else if(!a.stable&&collapse.has(id)){",
                "        }else if(!a.stable&&awaiting.has(id)){continue;\n        }else if(!a.stable&&collapse.has(id)){",
            ),
            (
                "while(clock()<to){const event=session.nextEventAt(),t=Math.min(to,event??to);",
                """while(clock()<to){
      for(const [id,when] of awaiting)if(when===clock())settle(id);
      const event=session.nextEventAt(),t=Math.min(to,event??to,...awaiting.values());
      need(t>=clock(),'skipped casualty turn');""",
            ),
            (
                "advance(Math.max(clock(),turns.nextOwnTurnAt(id)));session.scheduleOwnTurn(",
                """advance(Math.max(clock(),turns.nextOwnTurnAt(id),slotSpent.get(id)??0));settle(id);
    if((slotSpent.get(id)??0)>clock())return {at:clock()};
    session.scheduleOwnTurn(""",
            ),
            (
                "clock,horizon,dice,prone,place:id",
                "clock,horizon,dice,lane,prone,place:id",
            ),
            (
                "const amount=dice.sum(2*ctx.attempt.rank,4)",
                "const amount=lane('word',ctx.actorId,ctx.attempt.target).sum(2*ctx.attempt.rank,4)",
            ),
            ("clock()+dice.die(4)*3600", "clock()+lane('wake',id).die(4)*3600"),
        ],
    )


def policy(files):
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "function march(p,path,group=party){",
                """// A casualty is not teleported to the healer. Use actual local, visible
// and paid offers; items remain where they fell until picked up.
function help(id,v){
  const get=(name,fields)=>v.attempts.find(is(name,fields));
  if(id==='cleric'&&process.env.VAULT_POLICY!=='unassisted'){
    const seen=v.visible.people.filter(t=>party.includes(t.id)&&t.prone&&!t.conscious);
    for(const t of seen){
      const heal=v.attempts.filter(d=>is('cast-healing-word',{target:t.id,route:'slot'})(d))
        .sort((a,b)=>a.rank-b.rank)[0];
      if(heal)return heal;
    }
  }
  if(v.visible.prone&&get('stand'))return get('stand');
  const item=id==='wizard'?key:id==='rogue'?'shortbow':null;
  if(item&&!v.visible.held.includes(item))return get('take',{item,channel:'free'})??get('take',{item});
}
function regroup(p){
  // Recover in place before advancing when nobody is currently engaged.
  if(process.env.VAULT_POLICY==='unassisted')return;
  for(let i=0;i<3;i++){
    const v=p.view('cleric');
    if(!v.own.state.hp||!v.visible.people.some(t=>party.includes(t.id)&&t.prone&&!t.conscious))break;
    let cast=false;
    p.turn('cleric',v=>{const d=help('cleric',v);if(d?.adapterId==='cast-healing-word')cast=true;return d??null;});
    if(!cast)break;
  }
  for(const id of party)if(p.view(id).visible.prone&&p.view(id).own.state.hp)
    p.turn(id,v=>help(id,v)??null);
}
function march(p,path,group=party){""",
            ),
            (
                "!select(p,'cleric','cast-healing-word',{target:'kelson',route:'slot',rank:1})",
                """!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'}))""",
            ),
            (
                "      const i=path.indexOf(v.visible.at);",
                "      const d=help(id,v);if(d)return d;\n      const i=path.indexOf(v.visible.at);",
            ),
            (
                "      const a=v.attempts, seen=enemies(v);",
                "      const d=help(id,v);if(d)return d;\n      const a=v.attempts, seen=enemies(v);",
            ),
            (
                "  return clear();",
                """  if(clear()&&party.every(id=>!p.view(id).visible.enemies.some(g=>!g.down)))regroup(p);
  return clear();""",
            ),
            (
                "p.turn(id,v=>v.attempts.find(is('walk',{to:'white35-rim'}))??null);",
                "p.turn(id,v=>help(id,v)??v.attempts.find(is('walk',{to:'white35-rim'}))??null);",
            ),
            (
                "      if(v.visible.at!=='white35-rim')return null;",
                "      if(v.visible.at!=='white35-rim')return null;\n      const save=help(id,v);if(save)return save;",
            ),
        ],
    )


def independent(files):
    change(
        files,
        "doomvault_approach.mjs",
        [
            ("clock,horizon,dice,prone", "clock,horizon,lane,prone"),
            ("dice.die(4)+1", "lane('cell',cell).die(4)+1"),
            (
                "    const faces=auto?",
                "    const dice=lane('save',id,area(id),stat,dc);\n    const faces=auto?",
            ),
            (
                "    const near=distance<=5;",
                "    const dice=lane('attack',actor,target);\n    const near=distance<=5;",
            ),
            (
                "const damageRoll=(spec,crit)=>dice.sum",
                "const damageRoll=(spec,crit,dice)=>dice.sum",
            ),
            (":part,q.critical);", ":part,q.critical,lane('guard',id,target,i));"),
            (
                "const damage=roll.hit?dice.sum",
                "const damage=roll.hit?lane('shortbow',id,target).sum",
            ),
            ("raw=dice.sum(4,6)", "raw=lane('shards').sum(4,6)"),
            ("hit(id,dice.die(6),'fire'", "hit(id,lane('bonfire',id).die(6),'fire'"),
            (
                "hit(id,dice.sum(3,6),'necrotic'",
                "hit(id,lane('urn',id).sum(3,6),'necrotic'",
            ),
            (
                "        if(name==='Fireball'){",
                "        const dice=lane('cast',id,name,target);\n        if(name==='Fireball'){",
            ),
        ],
    )


def build(root, tactic):
    files = opened(arm.build(root, tactic))
    first_aid(files)
    independent(files)
    policy(files)
    return seal(root / "vault", files)


def driver(tactic):
    raw = arm.driver(tactic)
    before = "return {q,start,phases,stop,line,earlier,foe,problem,shots,"
    require(raw.count(before) == 1, "wrong combat driver")
    return raw.replace(
        before,
        """const care=r.history.filter(e=>['fallen','approach-save','healing'].includes(e.kind));
 const retrieval=audit.filter(e=>e.type==='completion'&&['stand','take'].includes(e.adapterId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.item??null,e.channel]);
 const final=r.positions.filter(e=>['wizard','cleric','warlock','rogue'].includes(e.id));
 return {q,start,phases,stop,line,earlier,foe,problem,care,retrieval,final,shots,""",
    )


def run(root, n, tactic, limit=None):
    require(tactic in ("chase", "post", "hold", "unassisted"), "unknown tactic")
    code = build(root, tactic)
    door.execute(
        root, n, code, driver(tactic), "aid-" + tactic, list(arm.plans(tactic))[:limit]
    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        sys.argv[3],
        int(sys.argv[4]) if len(sys.argv) > 4 else None,
    )
