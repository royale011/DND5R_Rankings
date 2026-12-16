"""Bind the new rules only to a verified child of the previous campaign."""

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

EXTRA = (
    "vigil_sequence.mjs",
    "vigil_response.mjs",
    "vigil_knowledge.mjs",
    "vigil_relay.mjs",
    "vigil_path.mjs",
)
EDITS = (
    "perch_day.mjs",
    "perch_shore.mjs",
    "contest_day.mjs",
    "contest_rounds.mjs",
    "storm.mjs",
)


def build(source, out, uid, native):
    clone(source, out, native)
    files = {
        k: (source / uid / k).read_bytes() for k in verify_bundle(source / uid, uid)
    }
    files.update({n: (HERE / n).read_bytes() for n in EXTRA})
    install(
        files,
        "perch_day.mjs",
        [
            (
                "import assert",
                "import {second as nextPhase} from './vigil_sequence.mjs';\nimport assert",
            ),
            (
                "  aid = s.league.coast.resolve(s);",
                """  assert.equal(pos(second).holder,null);
  return nextPhase(s,structuredClone(output('departed')));
  aid = s.league.coast.resolve(s);""",
            ),
        ],
    )
    files["perch_day.mjs"] = (
        files["perch_day.mjs"].split(b"  aid = s.league.coast.resolve(s);")[0] + b"}\n"
    )
    install(
        files,
        "perch_shore.mjs",
        [
            ("  function resolve(s) {", "  function resolve(s,sync) {"),
            (
                "      if (i) s.session.advanceTo(clock() + 6);",
                "      if (i){ s.session.advanceTo(clock()+6);sync();}",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "  const heroes = Object.entries(crew).map(([role, u]) => {",
                "  const makeHero=([role,u])=>{",
            ),
            (
                "  });\n  const [boss, ...mantles] = [",
                """  };
  const heroes=Object.entries(crew).map(makeHero);
  const [boss, ...mantles] = [""",
            ),
            (
                "    if (!seen || distance(boss, seen) > 10) fly(",
                "    if (!boss.guarding&&(!seen||distance(boss,seen)>10)) fly(",
            ),
            (
                "    geometry,\n    record,",
                """    addWizard(actor){
      assert.ok(!by('wizard')&&!present().length);
      const u=makeHero(['second',{actor,id:'wizard',point:PAD.second,sheltered:false,invisible:()=>false}]);
      u.escaped=true;heroes.push(u);units.push(u);
    },
    idle(turn){
      boss.legend=4;boss.cloud=false;boss.mock=false;
      const recharge=boss.breath?null:die(turn+'/Sablewing/breath-recharge',6);
      if(recharge!==null)boss.breath=recharge>=5;
      for(const u of foes.filter(t=>t.hp)){
        u.mock=false;
        if(u.static&&(turn>=u.static||die(turn+'/'+u.id+'/'+u.id+'/muddled/save',20)+u.save[3]>=17))u.static=null;
      }
      return recharge;
    },
    geometry,dark,
    record,""",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "import {bindContest}",
                "import {vaults} from './vigil_knowledge.mjs';\nimport {bindContest}",
            ),
            (
                "const entities=[piece,...equipment,",
                "const entities=[piece,...vaults,...equipment,",
            ),
            (
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,held,load",
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,held,contacts:()=>plain(contactLog),availableObject:id=>!!leaseFor(id)&&freeObjects.get(id)!==leaseFor(id).token,load",
            ),
            ("'west-open','perch-agree'", "'west-open','perch-agree','vigil-lift'"),
            (
                "day?.reach.after(session);song.complete",
                """day?.reach.after(session);
    if(d.adapterId==='draw-sapphire')league.vigil.defender.glimpse('draw',[165,90,0]);
    song.complete""",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {changes}",
                "import {continuation} from './vigil_relay.mjs';\nimport {changes}",
            ),
            (
                "  const passage=bindSteps",
                """  const vigil=continuation(h,{current:()=>battle,world,acting:id=>{acting=id;},instruct,
       flush:()=>floor.flush(),contacts:h.contacts,free:h.availableObject});
  const passage=bindSteps""",
            ),
            (
                "    floor,coast,adapters: [...floor.adapters,",
                "    encounter:()=>battle,vigil,floor,coast,adapters: [...vigil.adapters,...floor.adapters,",
            ),
            (
                "        floor.flush();world(() => b.end(u));floor.flush();",
                """        const earlier=floor.events.length;
        floor.flush();world(() => b.end(u));floor.flush();
        for(const item of floor.events.slice(earlier))
          if(item[4].includes(gem))vigil.defender.glimpse('drop',b.by(item[2]).point);""",
            ),
        ],
    )
    return seal(out, files)
