"""The substitute changes the scout, caster, responder and remaining resources."""

from .cove_eye_edition import install
from .live_pilot import HERE
from .tabletop_source import sources


def adapt(files):
    files.update(sources()[1])
    files["wing_trip.mjs"] = (HERE / "wing_trip.mjs").read_bytes()
    install(
        files,
        "signal_hail.mjs",
        [("S = 'wizard',", "S = 'warlock',"), ("P = 'warlock',", "P = 'wizard',")],
    )
    install(
        files, "bearing_alarm.mjs", [("const W = 'wizard';", "const W = 'warlock';")]
    )
    install(
        files,
        "cove_west.mjs",
        [
            (
                "      veil = {",
                "      veil = { ...(at(W)==='trail-65'?{second:true}:{}),",
            )
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {fieldTrip}",
                """import {relief as listen}from './signal_scene.mjs';
import {reenter}from './wing_trip.mjs';
import {fieldTrip}""",
            ),
            (
                "const returning=rescue(h,world);",
                """const revisit=reenter(h);
  let warning=null;
  const bell=listen(h,world,{active:()=>false,read:()=>({})},()=>warning,()=>0);
  const returning=rescue(h,world,bell,alarm=>{warning=alarm;});""",
            ),
            (
                "{adapters:[],active:()=>false,observedMove:()=>{},run:()=>null};",
                "{adapters:[...bell.adapters,...revisit.adapters],relief:bell,active:()=>false,observedMove:()=>{},run:()=>null};",
            ),
            (
                "    mend:wingCare.run,wingFlight,",
                "    reenter:revisit.run,mend:wingCare.run,wingFlight,",
            ),
        ],
    )
    install(
        files,
        "dens_inbound.mjs",
        [
            (
                "    s.execute(G, 'show-approach');",
                "    s.execute(G,'signal-agree');s.execute(G,'show-approach');",
            )
        ],
    )
    install(
        files,
        "dens_home.mjs",
        [
            ("rescue(h, world)", "rescue(h,world,relief,notify)"),
            (
                "      const bell=alarm(h,form,world,()=>false,()=>i,()=>probe.lookout.alarm);",
                """      notify(probe.lookout.alarm);
      relief.begin(s);
      const bell=alarm(h,form,world,()=>false,()=>i,()=>probe.lookout.alarm,relief.open,relief.clash);""",
            ),
            ("      if(able(B)){", "      ready=true;\n      if(able(B)){"),
        ],
    )
    install(
        files,
        "signal_party.mjs",
        [
            (
                "      if (!form.active()) {",
                """      const ownReturn=v.attempts.find(d=>d.adapterId==='dens-return');
      if(ownReturn)return ownReturn;
      if (!form.active()) {""",
            )
        ],
    )
    install(
        files,
        "signal_scene.mjs",
        [
            (
                "      news:radio.read(),",
                """      scoutPayments:log.filter(x=>x.type==='payment'&&x.actorId===S)
         .map(x=>[x.at,x.actionId,x.accepted,x.before[S].state.slots,x.after[S].state.slots]),
      exits:log.filter(x=>x.type==='completion'&&x.actorId===S&&x.adapterId==='dens-return')
         .map(x=>[x.at,x.actionId,x.declaration.to,x.changes.filter(y=>y.id===S).map(y=>[y.from,y.at])]),
      news:radio.read(),""",
            )
        ],
    )
    k = "cove_west_run.mjs"
    text = files[k].decode()
    files[k] = (
        text[: text.index("  const route=first.stop===")]
        + """
  const probe=first.stop==='returned'?s.league.probe(s,first):null;
  const retreat=probe && probe.outcome!=='declined'?structuredClone(s.league.homeward(s,probe,first)):null;
  const stopped=probe?.outcome==='alarm';
  const rescue=stopped?s.league.wingFlight.relief.settle(s,retreat):null;
  const source={seed:world.seed,first,probe,retreat};
  const final=team(s);
  const trip=retreat&&!stopped?s.league.reenter(s,first,probe,retreat,world.situation.wing):null;
  let visit=null;
  if(trip?.stage==='arrived'){
    assert.ok(s.league.add(s,W,null));
    world.situation.covered=world.b13Cover==='total';
    const last=finish(s,{...trip,deadline:first.night},policy);
    const prefix=structuredClone({seed:world.seed,label,...first,next:trip,last});
    visit=['hand-contact','entry-contact','guide-contact'].includes(last.stage)?
       complete(s,prefix,world.situation):{prior:prefix,after:null};
  }
  assert.deepEqual(s.session.assessment().executionFaults,[]);
  console.log(JSON.stringify({source,released,final,trip,rescue,visit}));
}
"""
    ).encode()
