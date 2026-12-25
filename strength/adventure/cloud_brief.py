"""Try actually briefing a backup before crossing, then finish the second handover."""

import json
import sys
from pathlib import Path

from . import cloud_features as features
from . import rejoin
from .chain_catalog import require
from .validation import digest


def build(root):
    return features.build(root)


def driver():
    text = features.driver()
    insertion = """
 const option=[];
 function backups(owner){
   if(q.remind){
     for(const id of ['rogue','warlock']){
       if(id===owner)continue;
       const a=p.view(owner);
       if(!a.visible.people.some(g=>g.id===id&&g.conscious))continue;
       const tell=a.attempts.find(d=>d.adapterId==='report'&&d.to===id&&
          ['need-disruption','black-gate-nature'].every(k=>a.facts.some(f=>d.factIds.includes(f.id)&&c(f).predicate===k))&&d.factIds.length===2);
       if(!tell)continue;
       const before=a.now;
       p.execute(owner,tell);
       const known=role(p.view(id),'g31');
       option.push({when:'brief',from:owner,id,before,after:known.at,known});
     }
   }
   if(!returnToOutpost(p,owner))return 'outpost';
   if(p.view(owner).own.state.hp){
     if(!gateWork(p,'g33',q.kind,phases,owner))return 'second rim';
     return deliverRoute(p,owner);
   }
   for(const id of ['rogue','warlock']){
     const me=()=>p.view(id);
     if(id===owner||!me().own.state.hp||me().visible.at!=='g33-rim'||me().visible.enemies.some(e=>!e.down))continue;
     if(!me().visible.people.some(g=>g.id===owner&&g.prone&&!g.conscious))continue;
     if(me().visible.held.includes('shortbow'))select(p,id,'stow',{item:'shortbow',channel:'free'});
     if(!select(p,id,'bind-wounds',{target:owner}))continue;
     const observed=me().visible.assessed.find(([who])=>who===owner)?.[1];
     if(!['dead','stable'].includes(observed))return 'care still needed';
     if(!select(p,id,'take',{item:key})||!carries(me(),key))return 'key not recovered';
     const status=role(me(),'g33');
     option.push({when:'recover',id,owner,observed,status});
     // Hand off a usable route even if no informed operator is present.
     if(status.how&&status.why&&!gateWork(p,'g33',q.kind,phases,id))return 'second rim';
     if(!me().own.state.hp||!carries(me(),key))return 'second rim';
     return deliverRoute(p,id);
   }
   return 'missing successor';
 }
"""
    text = text.replace(" const sender=", insertion + " const sender=")
    text = text.replace(
        """     else if(!returnToOutpost(p,sender))stop='outpost';
     else if(!gateWork(p,'g33',q.kind,phases,sender))stop='second rim';
     else stop=deliverRoute(p,sender);""",
        """     else stop=backups(sender);""",
    )
    text = text.replace(" return {q,fog,fogCosts,", " return {q,option,fog,fogCosts,")
    require(
        "else stop=backups(sender);" in text and "option,fog," in text,
        "changed succession",
    )
    return text


def cases(root, inputs):
    for q in features.cases(root, inputs):
        v = json.loads((root / "features" / (digest(q) + ".json")).read_bytes())
        if (
            v["stop"] == "second rim"
            and v["key"]["holder"] is None
            and any(h["hp"] for h in v["final"])
        ):
            for remind in (False, True):
                yield q | {"remind": remind}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    jobs = list(cases(root, rejoin.frozen()))
    require(len(jobs) == 24, "changed relief population")
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "brief", jobs)
