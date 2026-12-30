"""Separate a new PC's contribution at the gatehouse from the original party's remaining options."""

import sys
from pathlib import Path

from . import cloud_gate_report, rejoin, roving
from . import cloud_passage as basis
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "4ac32712cab6db0f95e72dcfbdbee793903d00bf3292d1e5ff1d79731ff7642c"
ARMS = ("original", "assisted", "delegate")


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = basis.build(root)
    require(p.name == PARENT, "missing original pair")
    f = opened(p)
    f["new-character.json"] = encode(read(roving.BOOK, roving.ZONE + "/5/entries/8"))
    # The newcomer has an independent preparation, identity and slot account.
    # It cannot be seen, contacted or used at any earlier encounter. Without
    # a recruitment request it is not constructed at all.
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  const members=pcIds.map((id,i)=>",
                """  const replacement='new-wizard';
  const added=proposal.newPC?[replacement]:[];
  if(proposal.newPC){
    held.set(replacement,new Set());
    initialItems.push({id:'new-wizard-pouch',kind:'item',holder:replacement},
       {id:'new-spellbook',kind:'item',holder:replacement});
  }
  const members=[...pcIds,...added].map((id,i)=>""",
            ),
            (
                "['Wizard','Cleric','Warlock','Rogue'][i]",
                "['Wizard','Cleric','Warlock','Rogue','Wizard'][i]",
            ),
            (
                "readableBook:()=>id==='wizard'&&onPerson('wizard-book',id)",
                "readableBook:()=>id===replacement?onPerson('new-spellbook',id):id==='wizard'&&onPerson('wizard-book',id)",
            ),
            (
                "  const allActors=[...pcIds,...npc.keys()];",
                "  const allActors=[...pcIds,...npc.keys(),...added];",
            ),
            (
                "    actors:[...party.actors.map(m=>({id:m.id,identity:m.identity,zone:'gatehouse',io:m.io}))",
                "    actors:[...party.actors.map(m=>({id:m.id,identity:m.identity,zone:m.id===replacement?'exterior':'gatehouse',io:m.io}))",
            ),
            (
                "(pcIds.includes(id)||scouts.includes(id)&&receiverAccepts)",
                "(pcIds.includes(id)||added.includes(id)||scouts.includes(id)&&receiverAccepts)",
            ),
            (
                "!pcIds.includes(o.actorId)&&!scouts.includes(o.actorId)",
                "!pcIds.includes(o.actorId)&&!scouts.includes(o.actorId)&&!added.includes(o.actorId)",
            ),
            ("targets:[...pcIds,...scouts]", "targets:[...pcIds,...scouts,...added]"),
            (
                "const inside=[...pcIds,...scouts]",
                "const inside=[...pcIds,...scouts,...added]",
            ),
            (
                "const identityFacts=id=>[...pcIds,...npc.keys()]",
                "const identityFacts=id=>[...pcIds,...added,...npc.keys()]",
            ),
            (
                "return [...pcIds,...scouts].filter(to=>",
                "return [...pcIds,...scouts,...added].filter(to=>",
            ),
            (
                "[...pcIds,...scouts].includes(recipient)",
                "[...pcIds,...scouts,...added].includes(recipient)",
            ),
            (
                "group:pcIds.includes(ctx.actorId)?pcIds:scouts",
                "group:added.includes(ctx.actorId)?added:pcIds.includes(ctx.actorId)?pcIds:scouts",
            ),
            (
                "  ordinary('physical-exit',",
                """  ordinary('introduce-newcomer','TftYP-DiT:115',o=>added.includes(o.actorId)&&
    current(o.actorId)&&at(o.actorId)==='exterior'&&body('wizard').dead&&able('rogue')&&at('rogue')==='gatehouse'&&
    heldBy('rebel-key','rogue')&&examined.get('rogue')?.get('wizard')==='dead'?[{}]:[],
    ctx=>yes([moveEffect([ctx.actorId],'exterior','gatehouse','teleport')]),
    ctx=>notes('new-member',{id:ctx.actorId,when:clock()}));
  ordinary('physical-exit',""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    text = basis.driver()
    old = """     if(status.how&&status.why&&!gateWork(p,'g33',q.kind,phases,id))return 'second rim';
     if(!me().own.state.hp||!carries(me(),key))return 'second rim';
     return deliverRoute(p,id);"""
    script = """     if(!status.how||!status.why||observed!=='dead'||id!=='rogue')return 'missing evidence';
     if(!select(p,id,'return-gatehouse',{key}))return 'cannot meet';
     check('at rendezvous');
     const join=q.aid!=='original',newcomer='new-wizard';
     if(join){
       if(!select(p,newcomer,'introduce-newcomer'))return 'no join';
       if(!select(p,newcomer,'interview',{target:'syranna'}))return 'no entry';
       if(!select(p,id,'report',{to:newcomer}))return 'no update';
       if(!knows(p.view(newcomer),'need-disruption')||!knows(p.view(newcomer),'black-gate-nature'))return 'uninformed';
       if(!select(p,newcomer,'entry-circle'))return 'cannot arrive';
     }
     if(!select(p,id,'entry-circle'))return 'cannot return';
     const operator=q.aid==='delegate'?newcomer:id;
     if(join){
       if(p.view(newcomer).visible.at!=='g33-rim'||me().visible.at!=='g33-rim')return 'absent backup';
       if(q.aid==='assisted'){
         if(!select(p,newcomer,'cast-dispel-magic',{route:'slot',rank:3,target:'g33'}))return 'no support';
       }else if(!select(p,id,'give',{item:key,target:newcomer}))return 'no handover';
     }
     check('replacement action');
     if(!gateWork(p,'g33',q.kind,phases,operator))return 'second rim';
     if(operator!==id&&!select(p,operator,'give',{item:key,target:id}))return 'no return handover';
     return deliverRoute(p,id);"""
    require(text.count(old) == 1, "missing handoff")
    text = text.replace(old, script)
    text = text.replace(
        "proposal:{closeOnDeath:q.closeOnDeath",
        "proposal:{newPC:q.aid!=='original',closeOnDeath:q.closeOnDeath",
    )
    text = text.replace(
        "day.party.actors.map(m=>",
        "day.party.actors.filter(m=>m.id!=='new-wizard').map(m=>",
    )
    text = text.replace(
        " return {q,transition,",
        """ const added=day.party.actors.find(m=>m.id==='new-wizard');
 const external=added?{hp:added.actor.hp,mod:added.actor.p.mod.Arcana,slots:added.actor.slots,initial:added.actor.p.slots,
    source:added.selection,prepared:added.actor.prepared.has('Dispel Magic'),where:p.view(added.id).visible.at}:null;
 const joined=audit.filter(e=>e.type==='completion'&&(e.actorId==='new-wizard'||e.declaration?.to==='new-wizard'||e.declaration?.target==='new-wizard')).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.target??null,e.payment?.cost?.rank??null]);
 return {q,external,joined,transition,""",
    )
    return text


def cases():
    for old in cloud_gate_report.selected().values():
        for arm in ARMS:
            yield old["q"] | {"remind": True, "closeOnDeath": False, "aid": arm}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "continuation", list(cases()))
