"""A separate, stronger assumption: count the actual flight right to the landmark."""

from .aid_edition import seal
from .cove_eye_edition import install
from .live_pilot import HERE
from .validation import verify_bundle

NEW = ("wing_mark.mjs",)
EDITS = (
    "storm_cove.mjs",
    "wing_flight.mjs",
    "cove_west_run.mjs",
    "treasury_return.mjs",
)


def patch(files):
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import assert",
                "import {mark as marker,trace}from './wing_mark.mjs';\nimport assert",
            ),
            (
                "  const step = () => rule.cost",
                "  const marks=marker(h,form.active,()=>i);\n  const step = () => rule.cost",
            ),
            (
                "      if (recognizable(rule, p, gate)) {",
                "      if (!picture&&recognizable(rule, p, gate)) {",
            ),
            (
                "        direction = 1;",
                "        // Continue to the physical landmark before turning.",
            ),
            ("i + direction < 3 ||", "i + direction < 2 ||"),
            (
                "        bearing: null,",
                "        bearing:trace(legs,marks.cells,plan.skip),",
            ),
            (
                "        watch: watch.log,",
                "        watch: watch.log,marks:marks.cells,",
            ),
            (
                "      fly(17, false);",
                """      let k=0;
      while(!reason&&form.active()&&++k<=5){
         const start=i;
         s.sceneTurn(W,v=>{
            if(i===2&&marks.cells.length===4){
              direction=1;
              if(form.wizard)return;
            }
            if(i===45&&direction===1)return;
            return v.attempts.find(x=>x.adapterId===marks.step.id)??
              v.attempts.find(x=>x.adapterId===move.id)??v.attempts.find(x=>x.adapterId==='dash');
         });
         const rec=s.turns().at(-1);
         turns.push([clock(),start,i,rec.moved,rec.movementBudget]);
         assert.ok(rec.moved>0&&clock()<first.night);
         if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));
         watch.act(i,k);
         if(form.wizard&&marks.cells.length===4||i===45)break;
      }
      if(a.hp&&form.active())assert.equal(marks.cells.length,4);""",
            ),
            (
                """      // The first glimpse is not enough. Use the unused part of that same
      // turn to look one square farther and turn back, then face pursuit.
      assert.ok(picture && i >= 17 && picture.at === join.at + 6);
      if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
      watch.act(i, 1);""",
                "      assert.ok(picture && picture.at === join.at + 6);",
            ),
            ("      fly(45, false);", "      assert.equal(i,45);"),
            (
                """      if (!join.first) s.session.advanceTo(s.session.nextOwnTurnAt(W));
      watch.act(i, watch.log.at(-1).round + 1);
      if (!a.hp) return finish('down');
      if (watch.visible(i)) return finish('pursued');""",
                "      assert.ok(!watch.poison());",
            ),
            ("adapters: [...form.adapters,", "adapters: [marks.step,...form.adapters,"),
            (
                "    s.execute(W, speak.id);",
                """    s.execute(W, speak.id);
    if(picture.report.bearing)h.day.receiveWalk(picture.report);""",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "    let packet=null;",
                """    let packet=null,measured=null;
    function receiveWalk(report){
      check(!measured&&report.to==='warlock'&&report.when===clock()&&able('wizard')&&able('warlock')&&at('wizard')==='cove'&&at('warlock')==='cove'&&report.id,'not reported in person');
      measured=structuredClone(report);
    }""",
            ),
            ("Array.isArray(h.reachInput.situation.packet)", "!!measured"),
            ("const off=h.reachInput.situation.packet;", "const off=measured.bearing;"),
            (
                "sourceRef:basis,basis:'reported-course'",
                "sourceRef:basis,speaker:'wizard',report:measured.id,basis:'reported-course'",
            ),
            (
                "const knows=id=>['wizard','warlock'].includes(id)&&packet?packet:null;",
                "const knows=id=>id==='warlock'&&packet?packet:null;",
            ),
            ("watch:vision,reach,pour,", "receiveWalk,watch:vision,reach,pour,"),
        ],
    )
    install(
        files,
        "treasury_return.mjs",
        [
            (
                "if (n.departure.heard) return end('shore-alert');",
                "// B2 holds its post. Record, but do not erase, the audible departure.",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  console.log(JSON.stringify({seed:world.seed,first,route}));",
                """  let visit=null;
  if(route?.picture?.report?.bearing){
    const next=afterFirst(s,result,world,policy);
    assert.equal(next.stage,'arrived');
    assert.ok(s.league.add(s,W,null));
    world.situation.covered=world.b13Cover==='total';
    const last=finish(s,{...next,deadline:first.night},policy);
    const prefix=structuredClone({seed:world.seed,label,...first,next,last});
    assert.equal(last.stage,'hand-contact');
    visit=complete(s,prefix,world.situation);
  }
  console.log(JSON.stringify({seed:world.seed,first,route,visit}));""",
            )
        ],
    )


def build(base, out):
    files = {n: (base / n).read_bytes() for n in verify_bundle(base, base.name)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    patch(files)
    return seal(out, files)
