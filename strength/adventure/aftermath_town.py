"""Extend a sealed Triboar session without touching the historical encounter."""

import json

from .aftermath_edition import ROOT, add, constants, ordinary
from .cove_eye_edition import install
from .field_profiles import require
from .validation import digest, encode

G = "adventure/giants.mjs"
T = "adventure/giants_turns.mjs"
B = "adventure/giants-binding.json"


def apply(body, parent, mode, policy, control):
    require(
        policy in ("usual", "aid", "mundane", "forward", "fallBack", "ordinaryBack")
        and mode in ("square", "alternating"),
        "unreviewed street condition",
    )
    constants(body, policy, mode)
    for k in ("aftermath_aid.mjs", "aftermath_distance.mjs", "aftermath_street.mjs"):
        add(body, k)
    b = json.loads(body[B])
    file = "5etools-src/data/spells/spells-xphb.json"
    spell = json.loads((ROOT / file).read_bytes())["spell"][86]
    require(
        spell["name"] == "Cure Wounds"
        and spell["source"] == "XPHB"
        and spell["range"]["distance"]["type"] == "touch"
        and spell["level"] == 1
        and "2d8" in spell["entries"][0],
        "changed treatment",
    )
    ptr = file + "#/spell/86"
    b["refs"]["Cure Wounds"] = {"ref": ptr, "sha256": digest(spell)}
    b["spells"]["Cure Wounds"] = {
        "level": 1,
        "range": 5,
        "sourceRef": ptr,
        "components": spell["components"],
    }
    if control:
        key, sel, src = ordinary(body, 5)
        require(b["picks"][1] == "Cleric:5:0:0:0:0", "different original")
        b["picks"][1] = key
        b["qualified"][key] = {
            "profileRef": sel["sourceId"],
            "profileSha256": digest(sel["profile"]),
            "armor": None,
            "shield": False,
            "strength": 12,
            "strengthWitness": src,
            "classRefs": [],
            "originRefs": [],
            "bookRef": None,
        }
        install(
            body,
            G,
            [
                ("if(i<=1)k.pouch", "if(i===0)k.pouch"),
                (
                    "The party consists of the unchanged level-five source Wizard/Cleric/Warlock/Rogue projections",
                    "The ordinary seat replaces the level-five Cleric",
                ),
            ],
        )
    body[B] = encode(b)
    install(
        body,
        G,
        [
            (
                "const gear={",
                """const gear={free,weight:id=>loans.filter(x=>owner(x.id)===id).reduce((a,x)=>a+x.lb,0)+(held('spellbook')===id?3:0),""",
            )
        ],
    )
    geometry = "adventure/giants_geometry.mjs"
    raw = body[geometry].decode()
    body[geometry] = (
        raw[: raw.index("export function range(")]
        + "export {range} from './aftermath_distance.mjs';\n"
        + raw[raw.index("export function routeDistance") :]
    ).encode()
    install(
        body,
        "adventure/giants_riders.mjs",
        [
            (
                "return Math.max(gridRange(a,b),Math.abs((a.z??0)-(b.z??0)));",
                "return gridRange(a,b);",
            )
        ],
    )
    turns = body[T].decode()
    old = turns[
        turns.index("  const first={p:at,cost:0,parent:null}") : turns.index(
            "  function stop(reason)"
        )
    ]
    install(
        body,
        T,
        [
            (
                "import {healAmount}",
                """import {townCare} from './aftermath_aid.mjs';
import {planWalk} from './aftermath_street.mjs';
import {step} from './aftermath_distance.mjs';
import {plan} from './aftermath_config.mjs';
import {healAmount}""",
            ),
            (
                "const linked=[r,...(r.rider?",
                "const linked=[r,...(aid.patient(r)?[aid.patient(r)]:[]),...(r.rider?",
            ),
            (
                "r.xy=[...to];if(fragment.holder",
                "r.xy=[...to];if(aid.patient(r))aid.patient(r).xy=[...to];if(fragment.holder",
            ),
            (
                "[r.id,r.rider,r.mount].filter(Boolean)",
                "[r.id,r.rider,r.mount,aid.patient(r)?.id].filter(Boolean)",
            ),
            (
                "const old=[...r.xy],known=",
                "const prior=frame.diagonals.get(r.id)??0;let carry=prior;const old=[...r.xy],known=",
            ),
            (
                old,
                """  planWalk(r,known,blockAt,hostile,way,budget,prior,goal,desired,distanceAt);
  let walked=0,spent=0;const actualPath=[],stepCosts=[],terrain=[];
  const slow=contacts=>contacts.some(b=>hostile(r,b));
  const price=(u,v,c,contacts)=>step(u,v,c,slow(contacts));
""",
            ),
            (
                "let cost=terrainCost(actual.contacts);",
                """const corner=()=>{
    if(previous[0]===q.p[0]||previous[1]===q.p[1])return false;
    return !!(blockAt(r,[previous[0],q.p[1]]).hard.length||blockAt(r,[q.p[0],previous[1]]).hard.length);
   };
   if(corner()){stop('blocked diagonal');break;}
   let [cost,nextCarry]=price(previous,q.p,carry,actual.contacts);""",
            ),
            (
                "let exitCost=0,exitFound=false;",
                "let cursor=carry,last=previous,exitCost=0,exitFound=false;",
            ),
            (
                "exitCost+=terrainCost(visibleStep.contacts);",
                """const [feet,after]=price(last,way[j].p,cursor,visibleStep.contacts);exitCost+=feet;cursor=after;last=way[j].p;""",
            ),
            (
                "actual=blockAt(r,q.p);cost=terrainCost(actual.contacts);",
                "actual=blockAt(r,q.p);[cost,nextCarry]=price(previous,q.p,carry,actual.contacts);if(corner()){stop('changed diagonal');break;}",
            ),
            (
                "   relocate(r,q.p);",
                """   carry=nextCarry;frame.diagonals.set(r.id,carry);terrain.push(+slow(actual.contacts));
   relocate(r,q.p);""",
            ),
            (
                "path:actualPath,stepCosts,unresolved:",
                "path:actualPath,stepCosts,prior,carry,terrain,passenger:aid.patient(r)?.id??null,unresolved:",
            ),
            (
                "frame={boundary,now,events:[]",
                "frame={boundary,now,diagonals:new Map(),events:[]",
            ),
            (
                " function spellReady(i,name){",
                """ function spellReady(i,name){
  if(['mundane','ordinaryBack'].includes(plan)&&['Healing Word','Cure Wounds'].includes(name))return false;
  if(name==='Cure Wounds'&&plan==='usual')return false;""",
            ),
            (
                "history.push({at:frame.now,...structuredClone(detail)})",
                "history.push({at:frame.now,round:frame.boundary.round,turn:frame.boundary.index,...structuredClone(detail)})",
            ),
            (
                "history.push({at:frame.now,action:name,actorId:id,...structuredClone(detail)})",
                "history.push({at:frame.now,round:frame.boundary.round,turn:frame.boundary.index,action:name,actorId:id,...structuredClone(detail)})",
            ),
            (
                " function pcTurn(_,i){",
                """ const aid=townCare({normal:chooseGiantsAction,pcs,ids,byId,zone,able,gear,view,range,data,move,visible,own,ref,cast,day,life,healAmount,relocate,note,frame:()=>frame});
 function pcTurn(_,i){""",
            ),
            (
                "  const v=view(i),choice=chooseGiantsAction(v);",
                """  if(aid.call(pc,view(i),budget))return true;
  const v=view(i),choice=aid.withdrawal(pc,v)??chooseGiantsAction(v);""",
            ),
            (
                "if(allGone&&!safe&&pcs.some(",
                "if(plan==='usual'&&allGone&&!safe&&pcs.some(",
            ),
            (
                "     trackLife();publicObserve();",
                """     aid.check();trackLife();publicObserve();""",
            ),
        ],
    )
    add(body, "aftermath_cover.mjs")
    page = "5etools-src/data/book/book-xdmg.json"
    pointer = "/bookData/0/data/1/entries/9/entries/5/entries/6/entries/0"
    rule = json.loads((ROOT / page).read_bytes())
    for k in pointer.split("/")[1:]:
        rule = rule[int(k)] if isinstance(rule, list) else rule[k]
    require(
        "corner" in rule and "Three-Quarters Cover" in rule, "unverified grid cover"
    )
    b["refs"]["town-cover"] = {"ref": page + "#" + pointer, "sha256": digest(rule)}
    body[B] = encode(b)
    install(
        body,
        T,
        [
            (
                "import {townCare}",
                "import {tentCover} from './aftermath_cover.mjs';\nimport {townCare}",
            ),
            (
                "  return {bonus:blockers.length?2:0,blockers,sourceRef:ref('cover detail')};",
                """  let bonus=blockers.length?2:0;
  if(structureSight(from,to)==='partial'){
    const result=tentCover(from,to,buildings,rayThroughBox);
    bonus=Math.max(bonus,result.bonus);
    note({action:'cover-assessed',id:from.id,target:to.id,...result,applied:bonus,sourceRef:ref('town-cover')});
  }
  return {bonus,blockers,sourceRef:ref('cover detail')};""",
            ),
            (
                "  if(structureSight(r,target)==='partial'){missing('Partial structure cover degree for this attack is unbound');return;}",
                "",
            ),
            (
                "  if(structureSight(pc,r)==='partial'&&!['Magic Missile','Sacred Flame'].includes(name)){missing('Partial structure cover degree for PC attack is unbound');return false;}",
                "",
            ),
            (
                "note({action:'Healing Word',id:pc.id,target:t.id,rank,rolled",
                "note({action:'Healing Word',id:pc.id,target:t.id,from:[...pc.xy],to:[...t.xy],distance:range(pc,t),rank,rolled",
            ),
            (
                "return {target:t.id,range:range(pc,t)};",
                "return {target:t.id,from:[...pc.xy],to:[...t.xy],distance:range(pc,t),range:range(pc,t)};",
            ),
        ],
    )
    path = "5etools-src/data/book/book-xphb.json"
    ptr = "/bookData/0/data/1/entries/16/entries/3/entries/9/entries/2"
    rule = json.loads((ROOT / path).read_bytes())
    for k in ptr.split("/")[1:]:
        rule = rule[int(k)] if isinstance(rule, list) else rule[k]
    require("willingly" in rule and "Prone" in rule, "unreviewed forced stop")
    b["refs"]["crowd"] = {"ref": path + "#" + ptr, "sha256": digest(rule)}
    body[B] = encode(b)
    install(
        body,
        T,
        [
            ("import {planWalk}", "import {planWalk,escapeStep,fallOnOverlap}"),
            ("  function stop(reason){", "  function stop(reason,rejected){"),
            (
                "if(inside){frame.movementUnresolved=true;missing('Movement continuation inside occupied space needs a legal reroute; this turn is unresolved, not a voluntary endpoint');}",
                """if(!inside||!able(r.actor))return;
   const seen=new Set(bodies().filter(b=>visible(r,b)).map(b=>b.id));
   const leave=escapeStep(r,goal.xy,budget-spent,carry,seen,blockAt,rejected);
   frame.forced.add(r.id);
   const before=[...r.xy],left=budget-spent;
   if(!leave){note({action:'no-escape-step',id:r.id,before,left});return;}
   const future={...r,xy:leave.p};
   const clear=()=>{
     const b=blockAt(r,leave.p);
     return !b.hard.length&&!b.contacts.length&&
       (before[0]===leave.p[0]||before[1]===leave.p[1]||
        (!blockAt(r,[before[0],leave.p[1]]).hard.length&&!blockAt(r,[leave.p[0],before[1]]).hard.length));
   };
   if(!clear()||(!disengage&&!provoke(r,future))||!able(r.actor)||gaps.size||!clear()){
     note({action:'escape-blocked',id:r.id,before,left});return;
   }
   const rider=r.rider?byId.get(r.rider):null,was=rider&&[...rider.xy];
   relocate(r,leave.p);observeMotion(r,before);if(rider)observeMotion(rider,was);
   actualPath.push([...leave.p]);stepCosts.push(leave.cost);terrain.push(0);walked+=5;spent+=leave.cost;
   carry=leave.next;frame.diagonals.set(r.id,carry);
   if(isGiant(r))markOrigin(r,before,leave.p);
   note({action:'escape-step',id:r.id,before,to:leave.p,cost:leave.cost,left});""",
            ),
            (
                "stop('destination cannot be entered or used as an endpoint')",
                "stop('destination cannot be entered or used as an endpoint',q.p)",
            ),
            ("stop('blocked diagonal')", "stop('blocked diagonal',q.p)"),
            (
                "frame={boundary,now,diagonals:new Map()",
                "frame={boundary,now,forced:new Set(),diagonals:new Map()",
            ),
            (
                "     aid.check();trackLife();publicObserve();",
                """     for(const name of frame.forced){
       const body=byId.get(name);
       if(!able(body.actor)||body.departed)continue;
       const contact=blockAt(body,body.xy).contacts;
       if(!contact.length)continue;
       if(body.rider||body.mount){missing('Forced shared space with a mounted creature requires a fall and landing check');continue;}
       const prone=fallOnOverlap(body,contact);
       if(prone){body.actor.prone=true;body.dodging=false;}
       note({action:'forced-overlap',id:name,others:contact.map(b=>b.id),point:[...body.xy],prone,sourceRef:ref('crowd')});
     }
     aid.check();trackLife();publicObserve();""",
            ),
        ],
    )
