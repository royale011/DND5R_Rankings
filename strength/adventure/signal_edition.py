"""Install the agreement, real calls and timed response in the same registered session."""

from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE
from .validation import verify_bundle

NEW = ("signal_hail.mjs", "signal_messages.mjs", "signal_party.mjs", "signal_scene.mjs")
EDITS = (
    "wing_flight.mjs",
    "cove_west_run.mjs",
    "bearing_alarm.mjs",
    "storm.mjs",
    "wing_form.mjs",
)


def build(src, uid, out):
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    files.update({k: (HERE / k).read_bytes() for k in NEW})
    install(
        files,
        "storm.mjs",
        [
            (
                "import {westRoom,",
                "import {routes as searchEdges}from './signal_party.mjs';\nimport {westRoom,",
            ),
            ("edges:[...backEdges,", "edges:[...searchEdges,...backEdges,"),
            (
                "    league.wingFlight.observedMove(session,id,d.adapterId);",
                """    league.wingFlight.observedMove(session,id,d.adapterId);
    if(id==='rogue'&&d.adapterId==='move')league.wingFlight.relief.prepare(westLane.indexOf(at(id)),id,actionId);""",
            ),
            (
                "moved:lease.moved,carried:carries(id)",
                "uttered:!!lease.uttered,moved:lease.moved,carried:carries(id)",
            ),
            (
                "before.object&&!after.object||",
                "before.uttered!==after.uttered||before.object&&!after.object||",
            ),
        ],
    )
    install(
        files,
        "wing_form.mjs",
        [
            (
                "    active,",
                "    lost(){assert.ok(!wizard&&!a.hp&&state.on);state.on=false;},\n    active,",
            ),
            (
                "if (!own(o.actorId, ch) || state || a.temp || !h.freeHand(W)) return [];",
                """if(state){
         if(wizard||state.on||!ready||o.actorId!==W||!able(W)||!leaseFor(W)||!channelFree(W,ch)||a.temp||!h.freeHand(W))return [];
       }else if(!own(o.actorId,ch)||a.temp||!h.freeHand(W))return [];""",
            ),
            (
                "      a.temp = wizard ?",
                "      if(state)leaseFor(W).movement=60;\n      a.temp = wizard ?",
            ),
        ],
    )
    install(
        files,
        "bearing_alarm.mjs",
        [
            ("shield, index,resolve)", "shield, index,resolve,understands)"),
            (
                "resolve().call.listeners.some(x=>x[3])",
                "resolve().call.listeners.some(x=>x[3]||understands(x[0]))",
            ),
            (
                "!resolve().call.listeners.some(x=>x[0]===v.id&&x[3])",
                "!resolve().call.listeners.some(x=>x[0]===v.id&&x[3])&&!understands(v.id)",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {alarm}",
                "import {relief as makeRelief}from './signal_scene.mjs';\nimport {alarm}",
            ),
            (
                "  const alert=alarm(h,form,world,shield,()=>i,check.decision);",
                """  const relief=makeRelief(h,world,form,check.decision,()=>i);
  const alert=alarm(h,form,world,shield,()=>i,check.decision,relief.open);""",
            ),
            ("  alert.open(first,r);", "  relief.begin(s);alert.open(first,r);"),
            (
                "if(alert.active())return alert.cross();",
                "if(alert.active()){relief.passing();return alert.cross();}",
            ),
            (
                "  return {observedMove:course.moved,",
                """  function later(s){
    if(!picture||picture.report||!able(W)||at(W)!=='cove'||at('warlock')!=='cove'||!able('warlock'))return null;
    if(form.active())s.sceneTurn(W,v=>v.attempts.find(x=>x.adapterId==='wing-revert'));
    s.session.advanceTo(Math.max(clock(),s.session.nextOwnTurnAt(W)));
    s.execute(W,speak.id);
    assert.ok(picture.report.bearing);
    h.day.receiveWalk(picture.report);
    return {picture:structuredClone(picture),course:course.report(s)};
  }
  return {later,observedMove:course.moved,""",
            ),
            (
                """        if (i === cove) return;
        return (
          v.attempts.find((x) => x.adapterId === move.id) ??
          v.attempts.find((x) => x.adapterId === 'dash')
        );""",
                """        if (i === cove) return;
        return relief.offer(v,'early')??v.attempts.find(x=>x.adapterId===move.id)??
          v.attempts.find(x=>x.adapterId==='dash')??relief.offer(v,'late');""",
            ),
            ("      alert.end();", "      alert.cross();relief.mark(s);alert.end();"),
            (
                "  if (form.wizard) return finish('ready');",
                "  relief.cover(s);\n  if (form.wizard) return finish('ready');",
            ),
            (
                "    s.execute(G, 'show-approach');",
                "    s.execute(G,'signal-agree');s.execute(G, 'show-approach');",
            ),
            (
                "return {later,observedMove:course.moved,adapters: [",
                "return {later,relief,observedMove:course.moved,adapters: [...relief.adapters,",
            ),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const checkIn={at:s.session.now,",
                "  s.execute(G,'signal-plan');\n  const checkIn={at:s.session.now,",
            ),
            (
                "?s.league.wingFlight.escape(s,route,first):null;",
                "?structuredClone(s.league.wingFlight.escape(s,route,first)):null;",
            ),
            (
                "  const final=team(s);",
                """  const rescue=s.league.wingFlight.relief.settle(s,escape);
  const later=rescue&&escape.status==='down'?s.league.wingFlight.later(s):null;
  const final=team(s);
  const report=(later??escape??route)?.picture?.report;
  let visit=null;
  if(report?.bearing&&final[2].role==='Bard'&&final.every(x=>x.hp>0&&x.where==='cove')){
    const next=afterFirst(s,result,world,policy);
    if(next.stage==='arrived'){
      assert.ok(s.league.add(s,W,null));
      world.situation.covered=world.b13Cover==='total';
      const last=finish(s,{...next,deadline:first.night},policy);
      const prefix=structuredClone({seed:world.seed,label,...first,next,last});
      visit=last.stage==='hand-contact'?complete(s,prefix,world.situation):{prior:prefix,after:null};
    }else visit={prior:{seed:world.seed,label,...first,next},after:null};
  }""",
            ),
            (
                "first,released,route,escape,final",
                "first,released,route,escape,rescue,later,final,visit",
            ),
        ],
    )
    return seal(out, files)
