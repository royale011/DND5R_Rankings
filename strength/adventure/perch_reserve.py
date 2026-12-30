"""Paid, scheduled backup on the new route. A watch at the destination must
actually be maintained. No automatic knowledge of a passenger's condition."""

from copy import deepcopy

from . import shore_trials, shuttle_edition
from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .validation import verify_bundle

PLANS = ("overdue", "standard")


def order(q, option):
    item = deepcopy(q)
    item["world"]["situation"].update(backup=option, priority="first", shuttle="secure")
    return item


def build(src, out, uid, native):
    clone(src, out, native)
    files = {
        name: (src / uid / name).read_bytes() for name in verify_bundle(src / uid, uid)
    }
    # The local approach ends before that policy's return path. Restore the
    # settlement hook in its own callable function, never the old approach.
    install(
        files,
        "contest_day.mjs",
        [
            (
                "floor.flush();world(() => b.end(u));floor.flush();",
                "floor.flush();\n        world(() => b.end(u));\n        floor.flush();",
            ),
            (
                "report,rally,relief,detour:recon.read,checkpoints",
                "report,rally,relief,checkpoints",
            ),
            (
                "adapters: [...floor.adapters,...coast.adapters,...passage.adapters,...recon.adapters,...relief.adapters,succession",
                "adapters: [...relief.adapters,succession,...floor.adapters,...coast.adapters,...passage.adapters,...recon.adapters",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [("u?.pc && !u.actor.dead && !u.escaped", "u?.pc && u.hp && !u.escaped")],
    )
    files[
        "storm_cove_policy.mjs"
    ] += b"\nexport function settleAtShore(s,end){\n    if(s.league.rally.settle(s))return end();\n}\n"
    shore_trials.apply(files)
    shuttle_edition.bind(files)
    install(
        files,
        "contest_day.mjs",
        [
            (
                "id:'wizard',point:PAD.second,sheltered:true,outside:true",
                "id:'wizard',point:PAD.second,sheltered:!situation.entryOpen,outside:true,invisible:()=>false",
            ),
            (
                "if(ally.escaped || !here(id))continue;",
                "if(ally.escaped || !here(id)||ally.invisible())continue;",
            ),
            (
                "      b.leave([id, depart(id)]);rally.arrived(s,[id,depart(id)]);",
                """      const companion=depart(id),solo=b.by(companion).escaped;
      const passengers=solo?[id]:[id,companion];
      b.leave(passengers,solo?null:{caster:id,who:companion});
      rally.arrived(s,passengers);""",
            ),
            (
                "      if(id===scout) {",
                """      if(id===pilot&&b.by(scout).escaped&&at(id)==='B13-entry'&&b.breathing(u)&&!b.attached(u).length) {
        const alone=v.attempts.filter(d=>d.adapterId===transport&&d.to==='cove'&&!d.companion).sort((a,c)=>a.rank-c.rank)[0];
        if(alone){flee=true;return alone;}
      }
      if(id===scout) {""",
            ),
            (
                "      assert.ok(at(id) === 'cove' && at(depart(id)) === 'cove');",
                "      assert.ok(at(id)==='cove'&&(b.by(depart(id)).escaped||at(depart(id))==='cove'));",
            ),
            (
                "    report,rally,relief,shore,shuttle,observer:",
                "    report,rally,relief,shore,shuttle,detour:recon.read,observer:",
            ),
        ],
    )
    install(
        files,
        "split_return.mjs",
        [
            (
                "effects: obstructed ? [] : ids.map((w) => ({ ...moveEffect([w], at(w), to), mode: 'teleport' })),",
                """effects:obstructed?[]:[...ids.map(w=>({...moveEffect([w],at(w),to),mode:'teleport'})),
               ...(to==='cove'&&ids.includes('warlock')?day.reach.leaveEffects('warlock'):[])],""",
            ),
            (
                "        mission.returned = clock();",
                "        if(v.ids.includes('warlock'))day.reach.returned('warlock');\n        mission.returned = clock();",
            ),
            (
                "        u.sheltered = v.to === anchor;",
                "        u.sheltered = v.to===anchor&&!h.situation.entryOpen;",
            ),
        ],
    )
    install(
        files,
        "split_rally.mjs",
        [
            ("q.duration === 7200", "q.duration === 8400"),
            (
                "    const observed = view(s),",
                """    // The two partners can still receive ordinary aid and leave together.
    // When all are back, let their own party controller do this.
    if(crew().length===4&&!trips.length)return;
    const observed = view(s),""",
            ),
        ],
    )
    install(
        files,
        "perch_shore.mjs",
        [
            ("  function resolve(s) {", "  function* rounds(s) {"),
            ("[guide, bard, guard, wizard].every", "[guide, bard].every"),
            (
                "    const b = current();",
                "    const b = current(), firstRound=b.round;",
            ),
            ("      if (i) s.session.advanceTo(clock() + 6);", "      if (i) yield;"),
            ("const n = b.round + i,", "const n = firstRound + i,"),
            (
                "if (!able(id) || s.session.nextOwnTurnAt(id) > clock())",
                "if (at(id)!==room || !able(id)||s.session.nextOwnTurnAt(id)>clock())",
            ),
            (
                "  return { adapters: [treat, spell, transfer], resolve };",
                """
  // The returnee's clock keeps running even when the Wizard stays behind.
  let last=null,sequence=null,done=false,arrival=null;
  function arrive(s) {
    if(!patient.hp) {
      assert.ok(!sequence&&at(guide)===room&&at(bard)===room);
      arrival=clock();sequence=rounds(s);
    }
  }
  function tick(s) {
    if(!sequence||last===clock()||done)return;
    assert.ok(last===null?clock()===arrival:last+6===clock());
    last=clock();done=sequence.next().done;
    if(!danger())h.resumeCargo();
  }
  function resolve(s){
    while(sequence&&!done){
      if(last===clock())s.session.advanceTo(clock()+6);
      tick(s);
    }
    return care;
  }
  return {adapters:[treat,spell,transfer],arrive,tick,resolve};""",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "const coast=dock(h,world,()=>battle);",
                "const coast=dock({...h,resumeCargo:()=>rally.refresh()},world,()=>battle);",
            ),
            (
                "b.leave(passengers,solo?null:{caster:id,who:companion});",
                "b.leave(passengers,solo?null:{caster:id,who:companion});if(!solo)coast.arrive(s);",
            ),
            ("      shore.tick(s);", "      coast.tick(s);shore.tick(s);"),
        ],
    )
    install(
        files,
        "perch_day.mjs",
        [
            (
                "import assert",
                "import {settleAtShore} from './storm_cove_policy.mjs';\nimport assert",
            ),
            (
                "        rankEligible: false,",
                """        assistance:{look:s.league.observer(),rally:s.league.rally.report(),rejoin:s.league.relief.report(),dock:s.league.shore.snapshot(),second:s.league.shuttle.log()},
        rankEligible: false,""",
            ),
            (
                "  const result = s.league.report();",
                """  const result = s.league.report();
  aid=s.league.coast.resolve(s);
  const special=settleAtShore(s,()=>true);
  if(special)return output(s.league.rally.delivered()?'installed':'couriers');""",
            ),
            (
                "  if (![B, G, W].includes(courier)) return output('withdrawn');",
                "  if(!ids.includes(courier))return output('withdrawn');",
            ),
            (
                "  s.journey(member(G).hp ? ids : [H, courier], 'square');",
                "  s.journey(ids.every(id=>member(id).hp)?ids:[...new Set([H,courier])],'square');",
            ),
            (
                "    s.sceneTurn(id, (v) =>\n      at(id) === 'vane'",
                "    if(at(id)!=='vane')s.sceneTurn(id, (v) =>\n      at(id) === 'vane'",
            ),
            (
                "  aid = s.league.coast.resolve(s);",
                "  // Any care at the landing was settled on its own initiative above.",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "if(!occupied&&to==='cove'&&ids.includes('rogue'))reach.returned(ctx.actorId);",
                "if(!occupied&&to==='cove'&&ids.includes('warlock'))reach.returned(ctx.actorId);",
            )
        ],
    )
    return seal(out, files)
