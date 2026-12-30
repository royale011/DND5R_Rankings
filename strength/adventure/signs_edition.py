"""An observable casting decision on the sealed 4D expedition, with matched alternatives."""

import json
from pathlib import Path

from . import burden_room as kit
from . import burden_shield as shield
from .cove_eye_edition import install
from .field_profiles import require
from .validation import encode

HERE = Path(__file__).parent
EXIT = "workshop_exit.mjs"
ROOM = "workshop.mjs"
AID = "aftermath_shop.mjs"
WARD = "burden_reaction.mjs"
STYLES = ("guard", "first", "triage", "name", "target")
ROUTES = ("column", "patient", "shell")
INFO = ("hit", "announced")


def assemble(parent, style, route):
    require(style in STYLES and route in ROUTES, "unregistered choice")
    body = kit.room.base.files(parent)
    cfg = json.loads(body["workshop.json"])
    require(
        route == "column" or cfg["picks"][1] == "Cleric:17:0:0:0:0", "different witness"
    )
    body["casting_signs.mjs"] = (HERE / "casting_signs.mjs").read_bytes()
    insert = (
        (HERE / "signs_watch.js.inc").read_text().replace("POLICY", json.dumps(style))
    )
    install(
        body,
        EXIT,
        [
            (
                "import {barrier}",
                "import {impression,decide,canInterrupt} from './casting_signs.mjs';\nimport {barrier}",
            ),
            (
                "  const shield=barrier({c,support,",
                insert
                + """

  const shield=barrier({c,support,consider,""",
            ),
            ("function opportunity(q){", "function opportunity(q,declare=false){"),
            (
                "    return {id:MAGE,kind:'Counterspell',form:",
                """    if(declare && !consider({id,spell:q.attempt.spell,target:q.attempt.target,
      afterStrike:false,components,fees:payable}))return null;
    return {id:MAGE,kind:'Counterspell',form:""",
            ),
        ],
    )
    # Re-check eligibility on commitment. The reaction holder must not
    # choose again on the same trigger via an adapter precheck.
    install(
        body,
        ROOM,
        [("op=exit?exit.opportunity(q):", "op=exit?exit.opportunity(q,true):")],
    )
    install(
        body,
        WARD,
        [
            ("barrier({c,support,", "barrier({c,support,consider,"),
            (
                "const rank0=witnessed?available()[0]:null;",
                """const fees=witnessed?available():[];
      const rank0=fees.length && consider({id,spell:'Shield',target:id,afterStrike:true,
        components:{verbal:true,somatic:true,materials:[]},fees})?fees[0]:null;""",
            ),
        ],
    )
    # One visible alternative before the third regular work turn, only
    # when the originally assigned colleague is on site and Bloodied.
    install(
        body,
        ROOM,
        [
            (
                "    const w=npc.state();return room==='13'?{room,pillars:",
                """    const w=npc.state();
    const wizard=member('wizard').actor;
    const wounded=id==='cleric' && room==='13' && at('wizard')===room && able('wizard') &&
      wizard.hp*2<=wizard.p.hp && !blockedSight[room]?.includes('wizard') && !exit?.inPassage?.('wizard');
    return room==='13'?{room,wounded,pillars:""",
            ),
            (
                "  const prior=cast(",
                """  // The golem is a legal creature target. In this conditioned room
  // no ongoing spell is active on it. The module's DC 19 is for a pillar.
  const testShell=cast('dispel-shell','Dispel Magic',o=>
    phase==='segment' && o.visible.room==='13' && o.visible.shell==='standing' &&
    o.visible.wounded && exit.canSeeShell(o.actorId)?['shell']:[],ctx=>({ok:true,apply:true}),
    ctx=>exit.tested(ctx.actorId,ctx.actionId));
  const prior=cast(""",
            ),
            ("adapters:[dispel,armor,", "adapters:[dispel,testShell,armor,"),
        ],
    )
    install(
        body,
        EXIT,
        [
            (
                "return {extra:support.extra,install,",
                """return {extra:support.extra,
    inPassage:id=>!!aid?.progress.get(id),
    canSeeShell:id=>activeShell() && distance(MAGE,id)<=rules['Dispel Magic'].row.range.distance.amount &&
      visible(MAGE).includes(id),
    tested:(id,action)=>logAt('tested-shell',{id,action}),install,""",
            ),
            (
                "function livingShell(id,w){",
                "function activeShell(){return world().spirit==='shell' && !!world().shell.hp;}\n  function livingShell(id,w){",
            ),
        ],
    )
    install(
        body,
        AID,
        [
            (
                "  const spell = (name, channel) => {",
                """  function prevention(id,t){
    return id==='cleric' && t==='wizard' && at(id)==='13' && inReach(id,t) && !carried(t)
      && !subject(id) && !progress.get(id) && !progress.get(t)
      && able(t) && actor(t).hp*2<=actor(t).p.hp;
  }
  const spell = (name, channel) => {""",
            ),
            (
                "      const targets = candidates(o);",
                """      const targets = candidates(o);
      if(name==='Heal'&&c.phase==='segment'&&able(id)&&c.active===id&&prevention(id,'wizard'))targets.push('wizard');""",
            ),
            (
                "({ ...claim, target: t, rank: x.cost.rank })",
                "({ ...claim,target:t,rank:x.cost.rank,...(actor(t).hp?{early:true}:{}) })",
            ),
            (
                "x.target === d.target &&",
                "x.target === d.target && x.early===d.early &&",
            ),
            (
                "inReach(ctx.actorId, target) && !actor(target).hp && !actor(target).dead",
                "inReach(ctx.actorId,target) && (!actor(target).hp || (name==='Heal' && prevention(ctx.actorId,target))) && !actor(target).dead",
            ),
            (
                "        prone.add(target);\n        logAt('aid-heal',",
                "        if(!portions.find(x=>x[0]===target)[1])prone.add(target);\n        logAt('aid-heal',",
            ),
        ],
    )
    # The PC's precommitment is separate from the observer's mandate.
    body["orders.json"] = encode({"route": route})
    return kit.room.base.seal(parent.parent, body)


def driver():
    body = shield.driver()
    install(
        body,
        "driver.mjs",
        [
            (
                "const { openWorkshopExit }",
                """const {readFileSync}=await import('node:fs');
const {route:assignment}=JSON.parse(readFileSync(resolve(folder,'orders.json')));
const { openWorkshopExit }""",
            ),
            ("  const orders = [],", "  let probed=null;\n  const orders = [],"),
            (
                "for (const name of keys) if (spend(find(name))) return;",
                "for (const name of keys) if (spend(find(name,d=>!d.early))) return;",
            ),
            (
                "    let decision = route('advance',",
                """    if(!probed && id==='cleric' && t.round<3 && here.wounded && !carry && target && spell &&
        !stoppedHere(here) && find('help-main',x=>x.early&&x.rank===6) && find('dispel-shell')) {
      // Recorder only. Neither side chooses its action from a history hash.
      const snapshot=h.result();
      probed={turn:t.round,prior:orders.length,history:digest([state(h),orders,snapshot.positions,snapshot.reactions.map(
        x=>[x.caster,x.status,x.at]),snapshot.world,snapshot.checks]),noticed:!!here.wounded};
      const choices={column:spell,patient:find('help-main',x=>x.early&&x.rank===6),shell:find('dispel-shell')};
      if(assignment!=='column'){
      assert.ok(spend(choices[assignment]));
      if(stoppedHere(h.player.view(id).observation.visible)) {
        for(let i=0;i<4;i++)if(!spend(find('withdraw-walk')))break;
      }
      h.end();
      return;
      }
    }
    let decision = route('advance',""",
            ),
            ("  const observation = {", "  const observation = {probed,"),
            (
                "['shield-response','follow'",
                "['notice','tested-shell','shield-response','follow'",
            ),
            (
                "JSON.stringify({q,rankEligible:false,decisions,",
                "JSON.stringify({q,probed:b.probed,rankEligible:false,decisions,",
            ),
        ],
    )
    return body
