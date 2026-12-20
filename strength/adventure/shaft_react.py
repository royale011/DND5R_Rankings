"""Trigger-scoped payments. The original parent, answers and no-reaction controls remain sealed."""

import hashlib
import json
from pathlib import Path

from strength.storage import ROOT

from . import controlled_rules
from . import shaft_edition as stage
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
TIME = "adventure/native_payments.mjs"
CAST = "adventure/party_battle.mjs"
SPELLS = {"Shield": 304, "Feather Fall": 133}


def edition(work, parent):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    files = opened(parent)
    work.mkdir(exist_ok=True)
    data = json.loads(files["adventure/ambush-binding.json"])
    packet = json.loads(files["packet.json"])
    for spell, index in SPELLS.items():
        ref = f"/spell/{index}"
        obj = read("spells/spells-xphb.json", ref)
        require(
            obj["name"] == spell and obj["level"] == 1 and obj["time"][0]["unit"] == "reaction",
            "reaction text",
        )
        for l in (1, 2):
            q = packet["selections"][data["picks"][str(l)][0]]
            if spell in q["profile"]["known"]:
                proof = q["access"]["prints"][spell]["sourceRef"]
                require(
                    proof["pointer"] == ref
                    and proof["path"] == "5etools-src/data/spells/spells-xphb.json"
                    and proof["sha256"] == hashlib.sha256((ROOT / proof["path"]).read_bytes()).hexdigest(),
                    "different print",
                )
        data["refs"]["react-" + spell] = {
            "ref": "5etools-src/data/spells/spells-xphb.json#" + ref,
            "sha256": digest(obj),
        }
    files["adventure/ambush-binding.json"] = encode(data)
    files["adventure/controlled-trigger.mjs"] = controlled_rules.HOOK
    files[TIME] = b"import {allowsReaction} from './controlled-trigger.mjs';\n" + files[TIME]
    files[CAST] = b"import {allowsReaction} from './controlled-trigger.mjs';\n" + files[CAST]
    install(
        files,
        TIME,
        [
            (
                "      if(!unit){",
                """      const reacting=base.unit==='reaction'&&base.number===1&&route==='slot'&&
         ['Shield','Feather Fall'].includes(spell)&&allowsReaction(a,spell);
      const offTurn=reacting&&spell==='Shield';
      if(!unit&&!reacting){""",
            ),
            (
                "const duration=base.number*unit+extraSeconds;",
                "const duration=reacting?0:base.number*unit+extraSeconds;",
            ),
            ("const channel=cast.timing", "const channel=reacting?'reaction':cast.timing"),
            ("ritual:route==='ritual',material:true", "ritual:route==='ritual',material:true,offTurn"),
            (
                "      if(!a.pay(c.spell,[c.route,c.rank]))return false;",
                """      const priorSlot=a.slotTurn;
      if(c.channel==='reaction'&&!allowsReaction(a,c.spell))return false;
      if(!a.pay(c.spell,[c.route,c.rank]))return false;
      if(c.channel==='reaction'){
        a.react=false;
        if(c.spell==='Shield')a.slotTurn=priorSlot;
      }""",
            ),
        ],
    )
    install(
        files,
        CAST,
        [
            (
                "      if(q.cost.duration!==6){",
                """      const immediate=q.cost.channel==='reaction'&&q.cost.duration===0&&allowsReaction(a,spell);
      if(!immediate&&q.cost.duration!==6){""",
            )
        ],
    )
    files[stage.ARENA] = b"import {atTrigger} from './controlled-trigger.mjs';\n" + files[stage.ARENA]
    files[stage.SCENE] = b"import {atTrigger} from './controlled-trigger.mjs';\n" + files[stage.SCENE]
    install(
        files,
        stage.ARENA,
        [
            (
                "  function hitPC(r,i,round){",
                """  function protect(a,id,spell){
    if(!able(a)||!a.react||!a.prepared.has(spell)||!a.slots.some(Boolean))return null;
    const before=a.slots.slice(),previous=!!a.slotTurn;
    return atTrigger(a,{spell},()=>{
      const cost=a.can(spell,1,{adventureFamily:'slot',offTurn:spell==='Shield',material:true});
      if(!cost)return null;
      need(cost[0]==='slot'&&a.pay(spell,cost)&&!a.react,'reaction refused');
      need(before[cost[1]-1]===a.slots[cost[1]-1]+1,'reaction slot');
      need(!!a.slotTurn===(spell==='Shield'?previous:true),'wrong turn budget');
      events({action:'reaction-cost',id,spell,area:current,sourceRef:ref('react-'+spell),rank:cost[1],
        before,after:a.slots.slice(),previous});
      return cost;
    });
  }
  function hitPC(r,i,round){""",
            ),
            (
                "      const bonus=melee?4:2,ac=a.p.ac,hit=face===20||face!==1&&face+bonus>=ac,critical=face===20;",
                """      const bonus=melee?4:2,critical=face===20;
      let ac=a.p.ac+(i===0&&shieldOn?5:0),hit=critical||face!==1&&face+bonus>=ac;
      // Commit only on an announced hit, before rolling damage.
      if(i===0&&hit&&!critical&&!shieldOn&&deal.guard==='day'&&protect(a,ids[0],'Shield')){
        shieldOn=true;ac+=5;hit=face+bonus>=ac;
        events({action:'defense',area:current,who:ids[0],against:r.id,face,bonus,ac,hit});
      }""",
            ),
            (
                "    current=which;encounters[which].started=true;",
                "    current=which;shieldOn=false;encounters[which].started=true;",
            ),
            (
                "      before(boundary,now,positions){",
                """      before(boundary,now,positions){
        if(boundary.kind==='turn'&&boundary.index===0)shieldOn=false;""",
            ),
            (
                "const cost=struck.can('Shield',1,{offTurn:true,adventureFamily:'slot'});\n        if(cost&&struck.pay('Shield',cost)){",
                """const cost=deal.guard==='off'?null:protect(struck,t.id,'Shield');
        if(cost){""",
            ),
            (
                "          if(test.damage){\n            a.hit(test.damage,day.rd[i]);prone.add(id);",
                """          if(test.damage){
            const protectedFall=i===0&&deal.fall&&held('wizard-pouch')===id&&protect(a,id,'Feather Fall');
            if(!protectedFall)a.hit(test.damage,day.rd[i]);
            test.paidFall=!!protectedFall;
            prone.add(id);""",
            ),
        ],
    )
    install(
        files,
        stage.SCENE,
        [
            ("const p=d.payload;\n      climbs.set", "const p={...d.payload};\n      climbs.set"),
            ("'incomplete actor action '+key", "'incomplete actor action '+key+' '+z?.reason"),
            (
                "      if(p.damage){actor(p.who).hit(p.damage,h.day.rd[ids.indexOf(p.who)]);npc.prone.add(p.who);}",
                """      if(p.damage){
        const who=p.who;
        const member=h.party.actors.find(m=>m.id===who);
        const a=member.actor;
        if(deal.fall&&who==='wizard'&&held('wizard-pouch')===who&&a.react&&able(a)&&a.prepared.has('Feather Fall')){
          atTrigger(a,{spell:'Feather Fall'},()=>{
            const snap=member.io.snapshot(),before=a.slots.slice();
            for(const grant of member.sourceInventory){
              if(grant.resource!=='Feather Fall'||!grant.families.includes('slot'))continue;
              const req={actorId:who,claim:{spell:'Feather Fall',route:'slot',grantId:grant.grantId}};
              const q=member.io.enumerate(req,snap).find(x=>x.cost.channel==='reaction'&&x.cost.duration===0);
              if(!q)continue;
              need(member.io.commit(req,{...q,expectedVersion:snap.version})&&!a.react,'fall payment');
              need(before[q.cost.rank-1]===a.slots[q.cost.rank-1]+1,'fall slot');
              p.paidFall=true;
              record('self-arrest',{id:who,before,after:a.slots.slice(),rank:q.cost.rank,sourceRef:ref('react-Feather Fall')});
              break;
            }
          });
        }
        if(!p.paidFall)a.hit(p.damage,h.day.rd[ids.indexOf(who)]);
        npc.prone.add(who);
      }""",
            ),
        ],
    )
    anchor = "adventure/check-start.mjs"
    files[anchor] = (HERE / "den_checkpoint.mjs").read_bytes()
    install(
        files,
        anchor,
        [
            (
                "const t=openAmbush({...q,policy});",
                """const t=openAmbush({...q,policy,returnMode:'adaptive',deal:{...q,guard:'day',fall:true,equip:true,resources:true}});""",
            ),
            (
                "      prefix:answer?",
                """      reactions:a.filter(e=>['defense','reaction-cost'].includes(action(e))).map(e=>[e.at,e.detail]),
      shields:a.flatMap(e=>(e.payments??[]).filter(c=>c.spell==='Shield').map(c=>[e.at,c.actorId,c.rank])),
      prefix:answer?""",
            ),
        ],
    )
    return seal(work, files)
