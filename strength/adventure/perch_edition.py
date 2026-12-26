"""A continuation of the surveyed room, including interruptions between two squares."""

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

FILES = ("perch_fall.mjs", "perch_move.mjs", "perch_day.mjs", "perch_shore.mjs")
EDITS = (
    "cove_west_run.mjs",
    "contest_day.mjs",
    "contest_rounds.mjs",
    "contest_space.mjs",
    "reach_scene.mjs",
    "storm_cove.mjs",
    "storm.mjs",
)


def build(source, out, uid, native):
    clone(source, out, native)
    files = {
        k: (source / uid / k).read_bytes() for k in verify_bundle(source / uid, uid)
    }
    files.update({k: (HERE / k).read_bytes() for k in FILES})
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import {noise,finish}",
                "import {complete} from './perch_day.mjs';\nimport {noise,finish}",
            ),
            (
                "  console.log(JSON.stringify({seed:world.seed,label,...first,next,last:finish(s,{...next,deadline:first.night},policy)}));",
                """  assert.ok(s.league.add(s,W,null));
  world.situation.covered=world.b13Cover==="total";
  const last=finish(s,{...next,deadline:first.night},policy);
  const prefix=structuredClone({seed:world.seed,label,...first,next,last});
  console.log(JSON.stringify(complete(s,prefix,world.situation)));""",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "if(alarm||sensingGap||league?.active()&&zone.startsWith('B13-'))return;",
                "if(alarm||sensingGap||league?.active()&&zone.includes('B13-'))return;",
            ),
            ("'open-passage','west-open'", "'open-passage','west-open','perch-agree'"),
            (
                "  return Object.freeze({party,session,league,west,",
                """  function entryFight(id){
    check(alarm&&!sensingGap&&at(id)==='B13-entry'&&contactLog.some(e=>e.seen&&e.actorId===id&&e.zone==='B13-entry'&&e.at===clock()),'no observed landing');
    day.reach.landing(id);alarm=false;
  }
  return Object.freeze({party,session,league,west,entryFight,""",
            ),
        ],
    )
    install(
        files,
        "reach_scene.mjs",
        [
            (
                "    battle(value){engaged=value;},",
                """    landing(id){assert.ok(!alert&&at(id)===spot);react(id,[],true,coords[spot]);alert.trigger='landing';},
    agreed(id){return choice()?.zone===spot&&choice().to===id;},
    signal(id){
      assert.ok(engaged&&alert&&at(id)===spot&&at(scout)===spot&&able(id)&&able(scout));
      agreements.set(scout,{to:id,zone:spot});
    },
    battle(value){engaged=value;},""",
            ),
            (
                "return p === scout && standing(id) && near(p) && alert?.actor === id;",
                """return p===scout&&alert?.actor===id&&at(id)===spot&&near(p)&&choice()?.zone===spot&&choice().to===id;""",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "&&able(p)&&load(p)<=strength(p)*15",
                "&&(able(p)||reach.beside(id,p)&&!member(p).actor.dead)&&load(p)<=strength(p)*15",
            ),
            (
                "||reach.beside(id,companion))&&able(companion))ids.push(companion);",
                "||reach.beside(id,companion))&&(able(companion)||reach.beside(id,companion)&&!member(companion).actor.dead))ids.push(companion);",
            ),
        ],
    )
    install(
        files,
        "contest_space.mjs",
        [
            (
                "  function valid(u, point, others) {",
                """  // Conservative exclusion below the bluff and above the pool.
  // The two spires on the floor are not free landing squares.
  function solid([x,y,z]){
    return (x<=130&&y<=80&&z<40)||(x<=135&&z<5)||(x===160&&(y===85||y===95)&&z<10);
  }
  function valid(u, point, others) {""",
            ),
            ("p[2] <= 80 &&", "p[2] <= 80 && !solid(p) &&"),
            (
                "const charge = rule.cost(u.point, p, phase);",
                """if(!rule.walk([u.point,p],{blocked:q=>footprint(u,q).some(solid)}))continue;
        const charge = rule.cost(u.point, p, phase);""",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "const rows = entry.rolls.map((v) => ({ ...v }));",
                """const rows = entry.rolls.map((v) => ({ ...v }));
  const guide=rows.find(q=>q.role==='guide');
  if(group.guide.invisible()){
    guide.dice=[guide.face,faces(seed,'guide/advantage')];
    guide.face=Math.max(...guide.dice);guide.total=guide.face+guide.mod;
  }""",
            ),
            (
                "      sheltered: u.sheltered,",
                "      sheltered:u.sheltered,invisible:u.invisible,",
            ),
            ("point: [...mount],", "point: [...entry.ledge],"),
            (
                "    if ((!u.pc && u !== boss)",
                "    if(u!==v&&v.pc&&v.invisible())return false;\n    if ((!u.pc && u !== boss)",
            ),
            (
                "      assert.ok(u?.pc && u.hp && !u.escaped",
                "      assert.ok(u?.pc && !u.actor.dead && !u.escaped",
            ),
            (
                "    record('attack', u.id,",
                """    if(u.role==='guide'&&u.invisible()) {
      by(crew.pilot.id).actor.con=''; record('veil-ended',u.id);
    }
    record('attack', u.id,""",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {alternative}",
                "import {dock} from './perch_shore.mjs';\nimport {bindSteps,extraEdges} from './perch_move.mjs';\nimport {alternative}",
            ),
            (
                "  const here = (id)",
                "  const coast=dock(h,world,()=>battle);\n  const passage=bindSteps(h,()=>battle,()=>acting,()=>pilot);\n  const here = (id)",
            ),
            (
                "    returnEdges: cuts.edges\n      .filter((e) => e.from === spot)\n      .map((e) => ({ from: e.to, to: spot, id: e.to + '>' + spot, sourceRef: ref })),",
                "    returnEdges:extraEdges(cuts),",
            ),
            (
                "    adapters: [...recon.adapters,",
                "    coast,adapters: [...coast.adapters,...passage.adapters,...recon.adapters,",
            ),
            (
                "    const granted = step(s, id, (v) => {",
                """    // A visibly fallen ally at the rendezvous can be treated. Dropping
    // one's own concentration does not grant a view through Darkness.
    if(id===pilot&&b.round>1&&b.by(scout).invisible()&&here(scout)&&b.distance(u,b.by(scout))<=5&&
       !b.by(scout).hp&&reach.agreed(id)){
       world(()=>{u.actor.con='';b.record('end-veil',id);});
    }
    const granted = step(s, id, (v) => {""",
            ),
            (
                "      if (wants() && (id === pilot || id === extra)) {",
                """      if(id===scout) {
        const opt=passage.decide(v,wants(),strategy);
        if(opt)return opt;
      }
      if(id===pilot&&situation.entryOpen&&!reach.report().discovery&&!wants()&&strategy==='recover'&&b.eyes(u,b.boss)){
        const inspect=v.attempts.find(d=>d.adapterId==='inspect-hoard');
        if(inspect)return inspect;
      }
      if ((wants()||!reach.report().discovery&&strategy==='recover') && (id === pilot || id === extra)) {""",
            ),
            (
                "          friend.hp &&",
                "          (friend.hp||!friend.actor.dead&&b.eyes(u,friend)) &&",
            ),
            (
                """      if (id === scout && !u.form) {
        const pick = v.attempts.find((d) => d.adapterId === 'take' && d.item === gem && d.channel === 'free');
        if (pick) return pick;
      }""",
                """      if(id===scout&&strategy!=='clear'&&!b.attached(u).length&&channelFree(id,'main')){
        const hold=v.attempts.find(d=>d.adapterId==='perch-dodge');
        if(hold)return hold;
      }""",
            ),
            (
                "      crew[role] = { actor: member(id).actor, id, point, sheltered: here(id) };",
                """      crew[role] = { actor:member(id).actor,id,point,sheltered:here(id)&&!situation.entryOpen||id===scout&&situation.covered,
        invisible:()=>id===scout&&member(pilot).actor.con==='Invisibility'&&clock()<situation.expiry };""",
            ),
            (
                "    const b = (battle = contest({ seed, entry: alert,",
                "    const b = (battle = contest({ seed, entry: {...alert,ledge:situation.ledge},",
            ),
            (
                "    const list = ['B13-cover', loot, 'collect', 'B13-cover', spot];",
                "    const list = ['B13-turn','B13-cover',loot,'collect','B13-cover','B13-turn',spot];",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,load",
                "coords,cuts,seed,situation,rule,day,action,operation,moveEffect,hidden,held,load",
            ),
            (
                "&&(!day||day.canTake(o.actorId,x.id))",
                "&&(!day||day.canTake(o.actorId,x.id)||(x.id==='B13-gem'&&league?.floor.loose(o.actorId)&&day.canLoad(o.actorId,x.id)))",
            ),
            (
                "const install=action('install',ref('conclusion'),o=>handCount(o.actorId)<2&&at(o.actorId)==='vane'",
                "const install=action('install',ref('conclusion'),o=>(handCount(o.actorId)<2||held.get(o.actorId)?.includes('B13-gem'))&&at(o.actorId)==='vane'",
            ),
            (
                "ctx=>{invRevision++;notice(ctx.actorId,at(ctx.actorId));});",
                """ctx=>{
          if(ctx.attempt.item==='B13-gem'&&league?.active())held.get(ctx.actorId).push('B13-gem');
          invRevision++;notice(ctx.actorId,at(ctx.actorId));});""",
            ),
            (
                "()=>{invRevision++;});\n  const transfer=operation",
                """ctx=>{const id=ctx.actorId;
          held.set(id,held.get(id).filter(x=>x!==ctx.attempt.item));invRevision++;});
  const transfer=operation""",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "    if (!u.hp) record('down', u.id);",
                """    if (!u.hp){if(u.pc){u.prone=true;u.fell=true;}record('down',u.id);}""",
            ),
            (
                "const advantage = edge || !eyes(v, u);",
                "const advantage = edge || !eyes(v,u) || (v.prone&&distance(u,v)<=5);",
            ),
            (
                "(v.dodge && eyes(v, u)) ||",
                "u.prone || (v.prone&&distance(u,v)>5) || (v.dodge && eyes(v,u)) ||",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {dock}",
                "import {changes} from './perch_fall.mjs';\nimport {dock}",
            ),
            (
                "  const passage=bindSteps",
                "  const floor=changes(h,()=>battle,()=>acting);\n  const passage=bindSteps",
            ),
            ("    coast,adapters:", "    floor,coast,adapters:"),
            (
                "...coast.adapters,...passage.adapters",
                "...floor.adapters,...coast.adapters,...passage.adapters",
            ),
            (
                "        world(() => b.end(u));",
                "        floor.flush();world(() => b.end(u));floor.flush();",
            ),
            (
                "      if(id===scout) {",
                """      const stand=v.attempts.find(d=>d.adapterId==='perch-rise');
      if(stand)return stand;
      if(strategy==='recover'&&floor.loose(id)){
         const pick=v.attempts.find(d=>d.adapterId==='take'&&d.item===gem&&d.channel==='free');
         if(pick)return pick;
      }
      if(id===scout) {""",
            ),
            (
                "const wants = () => retreat(strategy, b.present(), h.holder(gem) === scout);",
                "const wants=()=>retreat(strategy,b.present(),[scout,pilot].includes(h.holder(gem)));",
            ),
            (
                "      if(id===scout&&strategy!=='clear'",
                """      // Picking up and securing are separate object interactions. Use an
      // unspent action only after the escape movement has been paid.
      if(id===scout&&h.holder(gem)===scout&&here(id)){
        const stow=v.attempts.find(d=>d.adapterId==='stow'&&d.item===gem);
        if(stow)return stow;
      }
      if(id===scout&&strategy!=='clear'""",
            ),
        ],
    )
    return seal(out, files)
