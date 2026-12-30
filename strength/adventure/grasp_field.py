"""Two prospectively assigned waves. Preserve interruptions before the second trip."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import grasp_reserve as ready
from . import grasp_trials as base
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

NEW = ("grasp_choice.mjs",)
EDITS = (
    "perch_day.mjs",
    "cove_west_run.mjs",
    "vigil_relay.mjs",
    "vigil_sequence.mjs",
    "grasp_wait.mjs",
)
STARTS = (316412001, 326412001)
COUNT = 32
ARMS = ("closed", "direct", "step", "strict", "reserve")


def build(src, out, uid, native):
    _, parent = ready.timing.build(src, out, uid, native)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    files["grasp_choice.mjs"] = (HERE / "grasp_choice.mjs").read_bytes()
    # Keep every opening, including earlier accidents. Reuse the old paid route
    # if the first pair already returned with the item.
    day = (HERE / "perch_day.mjs").read_text()
    finish = day[day.index("  aid = s.league.coast.resolve(s);") :]
    # The collector already left the room with the sapphire. Shore aid
    # advances the same clock, but there is no loose gem left to secure.
    finish = finish.replace(
        "s.league.coast.resolve(s);", "s.league.coast.resolve(s,()=>{});"
    )
    raw = files["perch_day.mjs"].decode()
    files["perch_day.mjs"] = (
        raw[: raw.index("  assert.equal(pos(second).holder,null);")]
        + """  if(pos(second).holder===null)return nextPhase(s,structuredClone(output('departed')));
"""
        + finish
    ).encode()
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const next=afterFirst(s,result,world,policy);",
                """  if(first.stop!=='returned'){
    console.log(JSON.stringify({prior:{seed:world.seed,label,...first},after:null}));continue;
  }
  const next=afterFirst(s,result,world,policy);""",
            ),
            (
                "  console.log(JSON.stringify(complete(s,prefix,world.situation)));",
                """  console.log(JSON.stringify(['hand-contact','entry-contact','guide-contact'].includes(last.stage)?
    complete(s,prefix,world.situation):{prior:prefix,after:null}));""",
            ),
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {sidestep} from './grasp_choice.mjs';\nimport assert",
            ),
            (
                "  const unit = (id) => b().by(id);",
                """  const unit = (id) => b().by(id);
  let stepped=false;
  const evade=action('grasp-step',reference,o=>{
     if(local!==B||o.actorId!==B||stepped||!departed||back||clock()!==departed.at||!leaseFor(B))return [];
     const to=sidestep(b(),unit(B),unit(W),leaseFor(B),h.situation.grasp.step);
     return to?[{channel:'movement',to}]:[];
  },()=>({ok:true,apply:true}),(ctx)=>{
     const u=unit(B),t=leaseFor(B),to=ctx.attempt.to;
     const before=u.point,cost=rule.cost(before,to,t.diagonal??0);
     assert.ok(!stepped&&t.moved===0&&cost.feet===5&&cost.carry===0);
     t.moved+=cost.feet;t.diagonal=cost.carry;u.point=[...to];stepped=true;
     b().record('grasp-step',B,[before,u.point]);
     events.push({op:'step',who:B,at:clock(),id:ctx.actionId,from:before,to,feet:cost.feet,mate:unit(W).point,dragon:b().boss.point});
  });""",
            ),
            (
                "      if(departed){",
                """      if(departed&&id===B){
         responseWindow.resolve(s);
         v=s.view(B);
         const move=find(v,evade.id);
         if(move)return move;
      }
      if(departed){""",
            ),
            (
                "adapters:[...responseWindow.adapters,",
                "adapters:[evade,...responseWindow.adapters,",
            ),
            (
                "    rider:W,eligible,",
                """    rider:W,eligible,field:h.situation.grasp,
    completeRoute:(id)=>enough(id)&&available(id)&&at(id)===home,""",
            ),
        ],
    )
    # For the no-ruling control, spend the same interval coordinating.
    # Never ready an illegal attempt and never spend an inspiration on it.
    install(
        files,
        "grasp_wait.mjs",
        [("'grasp-ready',", "which.rule==='closed'?'grasp-wait':'grasp-ready',")],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "import assert",
                "import {decide,formation} from './grasp_choice.mjs';\nimport assert",
            ),
            ("  const marks =", "  let briefing=null;\n  const marks ="),
            (
                "        rankEligible:false,grasp:",
                "        briefing,rankEligible:false,grasp:",
            ),
            (
                "  if(rider!==W){",
                """  const seats=[W,'cleric'].map(who=>{
    const u=member(who);
    return {who,hp:u.hp,athletics:u.p.mod.Athletics,canGo:u.hp>0&&s.session.position(who).at==='cove',portal:v.completeRoute(who)};
  });
  const recommended=formation(seats);
  assert.equal(recommended,rider);
  const pilot=member(B);
  // Largest actual loss of HP from one hit, not the attack formula,
  // the monster's dice, its intent, or any estimate of future harm.
  const loss=Math.max(0,...prior.record.combat.tape.filter(x=>x[2]==='hit'&&x[3]===B).map(x=>x[6]-x[7]));
  const facts={pilot:pilot.hp,loss,backup:v.completeRoute(rider),room:!!d.location(),known:prior.reach.discovery?.finding==='loose',
     time:first.prior.night-s.session.now,fit:seats.some(x=>x.who===rider&&x.canGo),canPay:v.completeRoute(B)};
  const advice=decide(facts);
  const style=v.field.style;
  briefing={at:s.session.now,seats,recommended,facts,advice,style,state:v.state()};
  if(!advice[style])return out('defer');
  if(rider!==W){""",
            ),
        ],
    )
    return parent.name, seal(out, files)


def schedule():
    for m, side, uid, native, j in base.schedule():
        cases = []
        for start in STARTS:
            for seed in range(start, start + COUNT):
                for role in (("Ref", "Barbarian") if side else ("Wizard",)):
                    team = "guard" if role == "Ref" else "guest"
                    template = next(
                        q
                        for _, r, t, c, q in j
                        if r == role and t == team and c == "force"
                    )
                    for code in ARMS:
                        q = deepcopy(template)
                        q["world"]["seed"] = seed
                        opt = ready.settings(
                            "hard-song" if code == "strict" else "prepare-song",
                            team == "guard",
                        )
                        if code == "closed":
                            opt.update(
                                rule="closed", ready=False, song=False, rage=False
                            )
                        opt.update(
                            style="usual" if code == "reserve" else "urgent",
                            step=code != "direct",
                        )
                        q["world"]["situation"]["grasp"] = opt
                        cases.append(("hand", role, team, code, q))
        yield m, side, uid, native, cases


def protocol():
    return {
        "parent": ready.protocol(),
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (*NEW, "grasp_field.py", "perch_day.mjs")
        },
        "seeds": STARTS,
        "length": COUNT,
    }


def execute(src, out, workers):
    require(
        not out.resolve().is_relative_to(ROOT)
        and not out.resolve().is_relative_to(src)
        and not (out / "complete.json").exists(),
        "external output",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "invalid resume")
    heads = []
    for m, side, uid, native, cases in schedule():
        parent, program = build(src, out, uid, native)
        pairs = []
        for i in range(0, len(cases), 60):
            jobs = [x[-1] for x in cases[i : i + 60]]
            dest = out / f"{program.name}-{i}.json"
            if not dest.exists():
                rows = base.shared.main.parent.transport.jobs(program, jobs, workers)
                write(dest, encode([digest(jobs), digest(rows), rows]))
            x, y, data = json.loads(dest.read_bytes())
            require(
                len(data) == len(jobs) and x == digest(jobs) and y == digest(data),
                "mismatched receipt",
            )
            pairs.append([x, y])
            print(m, side, i + len(jobs), len(cases), flush=True)
        verify_bundle(program, program.name)
        heads.append([m, side, parent, program.name, pairs])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    execute(a.source.resolve(), a.out.resolve(), a.workers)
