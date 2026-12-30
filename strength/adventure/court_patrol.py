"""Clocked replacement squad and continuations. The roster and gate belong to the same Session."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import court_inquiry as inquiry
from . import handoff_door
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "e5ba776e99b2af7ceb247203821b8b6253bab88183ba866faad53945296f644b"
HERE = Path(__file__).parent
POLICY = "doomvault_approach_policy.mjs"


def files_at(parent):
    require(parent.name == PARENT, "different itinerary")
    files = opened(parent)
    f = "doomvault_approach.mjs"
    change(
        files,
        f,
        [
            (
                "  const keys=[];",
                """  loc('reserve35','off-board','reserve',[0,0,0]);link('reserve35','post35',5);
  loc('lip35','35',A,[0,5,0]);link('area35','lip35',5);
  loc('base34','34',A,[20,0,0]);link('lip35','base34',30);link('base34','shard-middle',5);
  link('area32','survey-south',5);
  loc('survey-bend','32',B,[40,0,0]);link('survey-d11','survey-bend',20);link('survey-bend','survey-d0',15);
  const keys=[];""",
            ),
            (
                "    for(const k of keys)held.get",
                """    for(const id of replacements){
      spawn(id,id.startsWith('relief-gnoll')?'Gnoll':'Orc','reserve35');
      hostile.get(id).ready=false;
    }
    for(const k of keys)held.get""",
            ),
            (
                "  function visible(a,b){",
                """  function visible(a,b){
    const shelf=[at(a),at(b)].find(k=>k.startsWith('shelf-'));
    if(shelf&&at(a)!==at(b)){
      const outside=at(a)===shelf?at(b):at(a);
      if(shelf.slice(6)!==openedCell||outside!=='survey-'+openedCell)return false;
    }""",
            ),
            ("  function afterHit(h){", "  function afterHit(h){\n    loss(h.id);"),
            (
                "  function install({adapters,ordinary,mutation,yes}){",
                (HERE / "court_patrol.js.inc").read_text()
                + "  function install({adapters,ordinary,mutation,yes}){",
            ),
            (
                "    social(ordinary,yes,npcAction);",
                "    registerRelief(npcAction,yes);\n    social(ordinary,yes,npcAction);",
            ),
            (
                "    if(due){\n      due=false;",
                "    if(due){\n      due=false;\n      nextPatrol();",
            ),
            (
                "  const thisApproach={keys,roster,",
                "  const thisApproach={keys,roster,changeShift,muster,",
            ),
            (
                "  function npcDestination(id){",
                "  function npcDestination(id){\n    if(replacements.includes(id))return null;",
            ),
            (
                "    undisturbed:area(id)==='32'&&guardsIn('32').length===0&&[...armedCells.keys()].every(g=>body(g).dead),",
                "",
            ),
        ],
    )
    change(
        files,
        "doomvault.mjs",
        [
            (
                "bindApproach({proposal,transport:",
                "bindApproach({proposal,pickup:(item,to,pos)=>custody(item,null,to,pos),transport:",
            ),
            (
                "      if(d.event==='initial-state')return",
                "      if(d.event==='shift')return yes([full.changeShift()],d);\n      if(d.event==='initial-state')return",
            ),
            (
                "      if(d.event==='intro-gift'){introDone",
                "      if(d.event==='shift'){full.muster();return;}\n      if(d.event==='intro-gift'){introDone",
            ),
            (
                "pcIds.every(i=>able(i))&&full.view(id).undisturbed;",
                "pcIds.every(i=>able(i));",
            ),
            (
                "    full?.reconcile();",
                """    full?.reconcile();
    for(const [id,record] of spent){
      if(full.view(id).enemies.some(e=>!e.down)){
        need(session.interrupt(id,'visible patrol',ref('area35')),'missing interruption');
        need(!spent.has(id),'reading still active');
      }
    }""",
            ),
            ("  function advance(to){", "  function advance(to,reader=null){"),
            (
                "session.advanceTo(t);reconcile();}",
                "session.advanceTo(t);reconcile();if(reader&&!spent.has(reader)&&clock()<to)return {at:clock()};}",
            ),
            (
                "const actionId=session.start(q);advance(q.at+q.duration);",
                "const actionId=session.start(q);advance(q.at+q.duration,d.adapterId==='read-quarter'?id:null);",
            ),
        ],
    )
    change(
        files,
        POLICY,
        [
            (
                "      p.execute(id,read);\n      if(!peaceful())return 'research contact';",
                """      p.execute(id,read);
      if(!peaceful()){
        // The reader has no telepathic knowledge of the other side of the gate.
        // Only allies with an actual local target may act in this fight.
        if(!fight(p,{rounds:12})||!peaceful()||!get().own.state.hp)return 'research contact';
        const retry=get().attempts.find(is('read-quarter',{door}));
        if(!retry)return 'study still unsafe';
        p.execute(id,retry);
        if(!peaceful())return 'second contact';
      }""",
            ),
            (
                "  return !!portal&&living.every(id=>moved(p,id,'cross-black',{gate:'g31',portal},'g33-rim'));",
                """  if(!portal||!living.every(id=>moved(p,id,'cross-black',{gate:'g31',portal},'g33-rim')))return false;
  if(living.some(id=>p.view(id).visible.enemies.some(e=>!e.down))&&!fight(p,{rounds:16}))return false;
  return true;""",
            ),
        ],
    )
    return files


def build(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    return seal(root / "vault", files_at(inquiry.build(root)))


def driver():
    text = inquiry.driver()
    require(
        text.count("proposal:{source:q.source,") == 1
        and text.count("return {q,research,") == 1,
        "missing driver",
    )
    return text.replace(
        "proposal:{source:q.source,", "proposal:{lag:q.lag,source:q.source,"
    ).replace(
        "return {q,research,",
        """const patrol=r.history.filter(e=>['squad-lost','reinforcements','patrol-order','patrol-post','patrol-contact','patrol-move','guard-search','patrol-holds','recovered-key'].includes(e.kind));
 const duty=audit.filter(e=>e.type==='completion'&&e.actorId?.startsWith('relief-')).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??e.declaration?.target??null]);
 const shiftEnd=r.positions.filter(e=>e.id.startsWith('relief-')).map(e=>[e.id,e.at,e.hp,e.dead]);
 return {q,patrol,duty,shiftEnd,research,""",
    )


def run(root, n, options):
    code = build(root)
    handoff_door.execute(root, n, code, driver(), "watch", options)


def trials(old):
    require(
        old["code"] == PARENT and old["driver"] == digest(inquiry.driver()),
        "not a route",
    )
    if not any(t["kind"] == "reading-start" for t in old["research"]):
        return
    q = old["q"]
    for book in ("d9", "d6", "personal"):
        for dispatch in ("post", "entrance", "court"):
            yield q | dict(source=book, dispatch=dispatch, lag=3600)


def cases(root):
    for label in ("assured", "clear"):
        for q in inquiry.approaches(label):
            old = json.loads((root / "inquiry" / (digest(q) + ".json")).read_bytes())
            require(old["q"] == q, "foreign route")
            yield from trials(old)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    run(root, int(sys.argv[2]), cases(root))
