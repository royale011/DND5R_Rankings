"""The previous combat remains live. Bind the return to camp and mundane hiding."""

import sys
from pathlib import Path

from . import road_edition as ed
from .continuity_edition import opened, seal
from .convoy_edition import change

HERE = Path(__file__).parent


def install(files):
    files["adventure/road_meet.mjs"] = (HERE / "road_meet.mjs").read_bytes()
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {rendezvous} from './road_meet.mjs';\nimport {readFileSync}",
            ),
            (
                " const corridor=['gateIn'",
                """ const relief=rendezvous({orders,byId,moveBody,navigate,geometry,missing,note,clock});
 const corridor=['gateIn'""",
            ),
            (
                "  if(access&&v.order.main==='wait')return true;",
                """  if(relief(r,v,budget))return true;
  if(access&&v.order.main==='wait')return true;""",
            ),
            (
                "if(['secret','treasure'].includes(r.area)&&!invisible(r))list.push",
                "if(!r.delegate&&['secret','treasure'].includes(r.area)&&!invisible(r))list.push",
            ),
            (
                "if(!k.search.has('entered-secret-route')&&!invisible(r)&&!r.actor.prepared.has('Invisibility'))",
                "if(!r.delegate&&!k.search.has('entered-secret-route')&&!invisible(r)&&!r.actor.prepared.has('Invisibility'))",
            ),
            (
                "if(!k.search.has('entered-secret-route')&&!invisible(r))list.push",
                "if(!r.delegate&&!k.search.has('entered-secret-route')&&!invisible(r))list.push",
            ),
            (
                "if(!k.search.has('entered-secret-route')&&invisible(r)&&r.hidden===null)",
                "if(!k.search.has('entered-secret-route')&&(invisible(r)||r.delegate)&&r.hidden===null)",
            ),
            (
                "   if(!['outside','camp','secret','treasure'].includes(r.area))",
                """   if(r.delegate){
     need(r.hidden===null && !rows.some(n=>n.team==='steading'&&visible(n,r)), 'visible during mundane concealment');
     const nook=['treasure','secret'].includes(r.area)&&knowledge.get(r.id).search.has('entered-secret-route');
     const boulder=r.area==='outside'&&distance(r.xy,[585,-35,0])<EPS;
     if(!nook&&!boulder){missing('No verified hiding position');return false;}
     own(r,'Hide',ref('Hide'),()=>{
       const d=check(r,'Stealth',15);
       r.hidden=d.passed?d.total:null;
       return {...d,cover:nook?'inside the stone bend':'shielded roadside approach',point:[...r.xy]};
     });
     return true;
   }
   if(!['outside','camp','secret','treasure'].includes(r.area))""",
            ),
            (
                "if(q.passed)d.open=true;return {door:key",
                """if(q.passed)d.open=true;
     if(r.area==='foyer'&&!r.actor.dead&&['foyer-east-door','front-gate'].includes(key)){
       const ears=rows.filter(n=>n.id.startsWith('u01-gate-')&&n.sleep&&structuralSight(r,n)&&distance(n.xy,r.xy)<=120&&!blockedSound(r.xy,n.xy));
       const loud=process.env.STEADING_LATCH==='loud'||r.hidden===null;
       note({action:'door-noise',key,id:r.id,hidden:r.hidden,loud,sleepers:ears.map(n=>n.id),point:r.xy});
       if(loud){
         r.hidden=null;
         sound(r,'door');
         if(ears.some(n=>!n.sleep))missing('Awake foyer guards require a fresh opposition policy');
       }
     }
     return {door:key""",
            ),
            (
                "  if(choice.kind==='route'){\n   const target=choice.handle;",
                """  if(choice.kind==='route'){
   if(r.delegate && r.area==='foyer' && rows.some(n=>n.id.startsWith('u01-gate-')&&!n.actor.dead&&!n.sleep)){
     missing('Active sentry in the foyer');return false;
   }
   const target=choice.handle;""",
            ),
        ],
    )


def build(root, program):
    files = opened(program)
    install(files)
    return seal(root / "units", files)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(build(root, ed.program(root, ed.source(root))))
