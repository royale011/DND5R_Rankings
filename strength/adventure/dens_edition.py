"""Extend only the sealed foot probe. B13 is replayed before B12 becomes active."""

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

NEW = (
    "dens_board.json",
    "dens_board.mjs",
    "dens_foes.mjs",
    "dens_walk.mjs",
    "dens_guards.mjs",
)
EDITS = (
    "storm.mjs",
    "vigil_relay.mjs",
    "contest_rounds.mjs",
    "grasp_foot.mjs",
    "vigil_sequence.mjs",
)


def build(src, out, uid, native):
    clone(src, out, native)
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    install(
        files,
        "storm.mjs",
        [
            (
                "import {vaults}",
                "import {places as ground,edges as trailEdges} from './dens_board.mjs';\nimport {vaults}",
            ),
            (
                "  extension?.map(coords,paths);",
                "  extension?.map(coords,paths);Object.assign(coords,ground);",
            ),
            (
                "  const stock=!!extension",
                """  if(situation.dens){
     equipment.push({id:'dens-sconce',kind:'item',zone:'B13-entry'});
     physical['dens-sconce']={name:'lit sconce',lb:1};
  }
  const stock=!!extension""",
            ),
            ("edges:[...links,lane", "edges:[...trailEdges,...links,lane"),
            (
                "'perch-agree','vigil-lift'",
                "'perch-agree','vigil-lift','dens-torch','dens-lift','dens-douse'",
            ),
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {withdrawal}from './dens_walk.mjs';\nimport assert",
            ),
            (
                "  const foot=byFoot",
                "  const route=withdrawal(h,access,W,defender);\n  const foot=byFoot",
            ),
            (
                "const solo=single||(!inward&&v.actor.dead);",
                "const solo=single||(!inward&&v.actor.dead)||(route.active()&&id===B&&at(W)!==from);",
            ),
            (
                "if (!back || at(stone) !== home",
                "if ((!back&&!route.active()) || at(stone)!==home",
            ),
            (
                "adapters:[...foot.adapters,",
                "route,adapters:[...route.adapters,...foot.adapters,",
            ),
        ],
    )
    install(
        files,
        "grasp_foot.mjs",
        [
            (
                "  let marker = null;",
                "  let marker = null;const west=h.situation.grasp.alternative==='west';",
            ),
            (
                "h.situation.grasp.alternative === 'foot'",
                "(west||h.situation.grasp.alternative==='foot')",
            ),
            (
                "close(hero.point, [155, 110, 0])",
                "close(hero.point,[west?145:155,110,0])",
            ),
            (
                "  const step = action(",
                """  const bend=action('dens-bend',ref,o=>{
      if(!west||!marker||o.actorId!==mate||acting()!==mate||leaseFor(mate)?.token!==marker.token||at(mate)!==pile)return [];
      const u=b().by(mate);
      if(u.point[0]!==145)return [];
      const next=u.point[1]===110?[145,105,0]:[150,105,0];
      return b().geometry.valid(u,next,b().units.filter(x=>!x.escaped))&&b().eyes(u,{point:next})?[{channel:'movement',to:next}]:[];
    },()=>({ok:true,apply:true}),ctx=>{
       const u=b().by(mate),t=leaseFor(mate),next=ctx.attempt.to;
       const cost=h.rule.cost(u.point,next,t.diagonal??0);
       assert.ok(cost.feet===5&&t.moved+cost.feet<=t.movement);
       t.moved+=cost.feet;t.diagonal=cost.carry;
       events.push({op:'bend',id:ctx.actionId,who:mate,at:clock(),from:u.point,to:next,paid:t.moved});
       u.point=[...next];
    });
  const step = action(""",
            ),
            (
                "        i <= 0 ||",
                "        i <= 0 || (west&&i===6&&u.point[0]!==150) ||",
            ),
            (
                "    adapters: [disengage, step],",
                "    adapters: [disengage, step,bend],",
            ),
            (
                "    choose: (view) => view.attempts.find((v) => v.adapterId === (marker ? step : disengage).id),",
                """    choose: view=>{
       if(marker&&h.situation.dens.pack&&leaseFor(mate)?.token===marker.token){
         const free=view.attempts.find(x=>x.adapterId==='stow'&&x.channel==='free'&&x.item===mate+'-crowbar');
         if(free)return free;
       }
       return view.attempts.find(x=>x.adapterId===bend.id)??view.attempts.find(x=>x.adapterId===(marker?step:disengage).id);
    },""",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "  const eyes = (u, v) => {",
                """  let travel=null;
  const eyes = (u,v)=>{
    if(travel)return !!(u.hp&&!u.escaped&&!v.escaped&&travel.sees(u,v));""",
            ),
            (
                "    if (u.on) return;",
                "    if (u.on) return;\n    if(travel)return travel.fly(u,goal,feet,reach);",
            ),
            (
                "      const targets = units.filter(",
                """      if(travel){const cut=ray.cells.findIndex(p=>travel.clips(ray.start,p));if(cut>=0)ray.cells.length=cut;}
      const targets = units.filter(""",
            ),
            (
                "      } else a.deathSave({ die: () => d });",
                """      } else if(!(u.densPoison&&d===20)) a.deathSave({ die: () => d });
      else record('poison-prevents-recovery',u.id,d);""",
            ),
            (
                "{ ranged = false, extra = false, edge = false } = {},",
                "{ranged=false,extra=false,edge=false,far=false,venom=false,blunt=false}={},",
            ),
            (
                "      u.prone || (v.prone&&distance",
                "      far||u.prone || (v.prone&&distance",
            ),
            (
                "      record('dice', name, damage, add);",
                """      const toxin=venom?dice(address('venom'),6*mult,6):[];
      record('dice', name, [...damage,...toxin], add);""",
            ),
            (
                "      harm(v,points,name);",
                """      if(v.pc&&v.actor.rageOn&&blunt){record('resist',v.id,name,points,sum(toxin),Math.floor(points/2)+sum(toxin));points=Math.floor(points/2);}
      harm(v,points+sum(toxin),name);""",
            ),
            ("      u.mock ||", "      u.mock || !!u.densToxin ||"),
            (
                "    geometry,dark,",
                "    geometry,dark,outside(x){assert.ok(!travel);travel=x;},",
            ),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "  if (result === 'returned' || result === 'collision')",
                """  if(result==='foot-stop'){
    const previous=structuredClone(out(result));
    const route=v.route.run(s,previous,v.play,v.conclude);
    return {previous,route};
  }
  if (result === 'returned' || result === 'collision')""",
            )
        ],
    )
    return seal(out, files)
