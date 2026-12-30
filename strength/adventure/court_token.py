"""Does taking a visible post-35 pendant change the reader's safety or the need to visit 32's stone?"""

import json
import sys
from pathlib import Path

from . import court_inquiry as inquiry
from . import court_patrol as patrol
from . import handoff_door
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "96056f39cbce9cf3754e456bac52fd7d87c44bcdfd2687537c72b2e39c54faa9"
CUNNING = ("class/class-rogue.json", "/classFeature/27")
ARMS = ("leave", "carry", "use", "both")


def files_at(parent):
    require(parent.name == PARENT, "wrong replacement")
    files = opened(parent)
    d = json.loads(files["doomvault.json"])
    ability = read(*CUNNING)
    require(
        ability["source"] == "XPHB"
        and ability["name"] == "Cunning Action"
        and ability["level"] == 2,
        "wrong ability",
    )
    d["rules"]["Cunning Action"] = dict(
        ref="5etools-src/data/" + "#".join(CUNNING), row=ability, sha256=digest(ability)
    )
    files["doomvault.json"] = encode(d)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  function inspect(id){",
                """  let recovered=null;
  function foundKey(id){
    return ['key-35','key-troll'].find(k=>at(k)===at(id)&&gateState().keyLive(k)&&
      session().position(k).holder===null);
  }
  function inspect(id){""",
            ),
            (
                "!body('thayan35').hp&&at('key-35')===at(id)&&gateState().keyLive('key-35')&&\n     session().position('key-35').holder===null;",
                "!!foundKey(id);",
            ),
            (
                "id===lead&&at(id)==='post35'&&arrivedAt",
                "id===lead&&!recovered&&area(id)==='35'&&arrivedAt",
            ),
            ("id=>inspect(id)?[{}]:[]", "id=>inspect(id)?[{item:foundKey(id)}]:[]"),
            ("w.pickup('key-35',ctx.actorId", "w.pickup(ctx.attempt.item,ctx.actorId"),
            (
                "held.get(ctx.actorId).add('key-35');",
                "recovered=ctx.attempt.item;held.get(ctx.actorId).add(recovered);",
            ),
            (
                "point:at(ctx.actorId),item:'key-35'",
                "point:at(ctx.actorId),item:recovered",
                2,
            ),
            (
                "id===lead&&gateState().canApply(id,'key-35'",
                "id===lead&&recovered&&gateState().canApply(id,recovered",
            ),
            (
                "gateState().applyKey(ctx.actorId,'key-35'",
                "gateState().applyKey(ctx.actorId,recovered",
            ),
            ("holding:gateState().held('key-35',lead)", "holding:recovered"),
            (
                "      if(route==='court'&&!gateState().held('key-35',lead))return;",
                "      // Inspect the approach instead of declaring the barrier closed from 45 feet away.",
            ),
            (
                "        act(lead,['relief-open']);",
                """        if(!recovered||!gateState().held(recovered,lead)){
          note('patrol-blocked',{point:at(lead),reason:'no key on inspected route'});return;
        }
        act(lead,['relief-open']);""",
            ),
            (
                "      if(orderTo.startsWith('survey-d'))",
                "      if(inspect(lead))act(lead,['relief-pickup']);\n      if(orderTo.startsWith('survey-d'))",
            ),
        ],
    )
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  ordinary('dash',ref('Dash')",
                """  ordinary('cunning-dash',ref('Cunning Action'),o=>o.actorId==='rogue'&&body(o.actorId).p.cls==='Rogue'&&
   body(o.actorId).p.level>=2&&turnLease?.actorId===o.actorId&&channel(o.actorId,'bonus')?[{channel:'bonus'}]:[],
   ()=>yes(),ctx=>{turnLease.movement+=body(ctx.actorId).p.speed;});
  ordinary('dash',ref('Dash')""",
            ),
            (
                "held:[...held.get(actorId)],prone:",
                """brightPendant:area(actorId)==='35'&&able(actorId)&&at(actorId)==='area35'&&
       position('key-35').holder===null&&at('key-35')==='post35'&&body('thayan35').dead,
       held:[...held.get(actorId)],prone:""",
            ),
        ],
    )
    file = patrol.POLICY
    change(
        files,
        file,
        [
            (
                "'follow-partner'], key='rebel-key';",
                "'follow-partner'];let key='rebel-key';\nexport const routeToken=()=>key;",
            ),
            (
                "export function enterOutpost(p){",
                "export function enterOutpost(p){\n  key='rebel-key';",
            ),
            (
                "export function reachCourt(p,{linger=false,post='near'}={})",
                "export function reachCourt(p,{linger=false,post='near',token='leave'}={})",
            ),
            (
                "  for(const id of others){\n    // Start all actors",
                """  // The pendant is visible in this control. The characters do not know
  // its zones until someone actually picks it up. Do not Dash past a threat.
  const safe=v=>v.visible.brightPendant&&!v.visible.enemies.some(e=>!e.down)&&!v.visible.prone;
  if(token!=='leave'&&safe(p.view('rogue'))){
    let index=0;
    const commands=[['cunning-dash',{}],['dash',{}],['walk',{to:'near35'}],['walk',{to:'post35'}],
       ['take',{item:'key-35',channel:'free'}],['walk',{to:'near35'}],['walk',{to:'area35'}]];
    p.turn('rogue',v=>{
      if(index===0&&(!safe(v)||v.visible.held.length>=2||v.visible.remainingMovement<30||
          !v.attempts.some(is('cunning-dash'))||!v.attempts.some(is('dash'))))return null;
      if(index===commands.length)return null;
      const [op,fields]=commands[index++];
      return v.attempts.find(is(op,fields))??null;
    });
    if(where(p,'rogue')!=='area35')return 'pendant return';
  }
  for(const id of others){
    // Start all actors""",
            ),
            (
                "    p.turn(id,v=>help(id,v)??v.attempts.find(is('walk',{to:'white35-rim'}))??null);",
                """    p.turn(id,v=>{
      const urgent=help(id,v);if(urgent)return urgent;
      const get=(op,fields)=>v.attempts.find(is(op,fields));
      if(token==='both'&&id==='warlock'&&v.visible.at==='area35'){
        const spare=get('take',{item:'key-troll',channel:'free'});
        if(spare)return spare;
      }
      if(id==='rogue'&&v.visible.held.includes('key-35')&&v.visible.at==='area35'){
        const give=get('give',{item:'key-35',target:'wizard',channel:'free'});
        if(give)return give;
        const away=get('stow',{item:'key-35',channel:'free'});if(away)return away;
      }
      if(id==='wizard'&&v.visible.held.includes('key-35')&&v.visible.held.includes('rebel-key')){
        const canUse=knowsZones(v,'key-35','Dread Legion Outpost','Hall of Necromancy');
        const use=['use','both'].includes(token)&&canUse;
        const stow=get('stow',{item:use?'rebel-key':'key-35',channel:'free'});
        if(stow){if(use)key='key-35';return stow;}
      }
      return get('walk',{to:'white35-rim'})??null;
    });""",
            ),
            (
                "  if(!walkTo(p,'wizard','stone32')",
                """  if(['use','both'].includes(token)&&key==='key-35'&&p.view('wizard').visible.held.includes(key)&&
     knowsZones(p.view('wizard'),key,'Dread Legion Outpost','Hall of Necromancy'))return null;
  if(!walkTo(p,'wizard','stone32')""",
            ),
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(patrol.build(root)))


def driver():
    code = patrol.driver()

    def sub(a, b):
        nonlocal code
        require(code.count(a) == 1, "controller drift")
        code = code.replace(a, b)

    sub("const {reachLaboratory,", "const {routeToken,reachLaboratory,")
    sub("C='cleric',key='rebel-key';", "C='cleric';let key='rebel-key';")
    sub("reachLaboratory(p,{clockwise:", "reachLaboratory(p,{token:q.token,clockwise:")
    sub(
        " const start={at:p.result().at",
        " key=routeToken();\n const start={at:p.result().at",
    )
    sub(
        "return {q,patrol,",
        """const retrievals=audit.filter(e=>e.type==='completion'&&['wizard','rogue','warlock'].includes(e.actorId)&&
  (['dash','cunning-dash','give','take','stow','apply-key','contact-stone','cross-white','open-black'].includes(e.adapterId)||
  e.adapterId==='walk'&&['post35','near35','area35'].includes(e.declaration.to)))
  .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration.item??e.declaration.key??e.declaration.to??null,e.declaration.target??null]);
 const access=['rogue','wizard','follow-lead'].map(id=>[id,...p.view(id).facts.filter(f=>f.subject==='key-35'&&f.predicate==='glyph-zones').map(f=>f.value)]);
 const tokens=r.keys.filter(k=>['rebel-key','key-35','key-troll'].includes(k.id));
 return {q,retrievals,access,tokens,patrol,""",
    )
    return code


def plans(label):
    require(label in ARMS, "choice")
    for q in inquiry.approaches("assured"):
        if q["tactic"] == "defend-chase":
            yield q | dict(
                tactic="defend-hold", dispatch="court", lag=3600, token=label
            )


if __name__ == "__main__":
    r = Path(sys.argv[1])
    handoff_door.execute(
        r,
        int(sys.argv[2]),
        build(r),
        driver(),
        "token",
        [q for k in ARMS for q in plans(k)],
    )
