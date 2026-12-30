"""A child of the shared, self-healing run. Keep every original file immutable."""

import json

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import encode, verify_bundle

NEW = ("grasp_action.mjs",)
EDITS = (
    "contest_rounds.mjs",
    "perch_shore.mjs",
    "vigil_relay.mjs",
    "vigil_response.mjs",
    "vigil_sequence.mjs",
)
BAR = "Barbarian:10:0:0:0:0"
ALT = "Barbarian:10:0:0:1:0"


def build(src, out, uid, native):
    clone(src, out, native)
    files = {k: (src / uid / k).read_bytes() for k in verify_bundle(src / uid, uid)}
    for name in NEW:
        files[name] = (HERE / name).read_bytes()
    doc = json.loads(files["storm.json"])
    if BAR in doc["growth"]:
        assert ALT in doc["growth"] and doc["subjects"] == ["Ref:10:0:0:0:0"]
        doc["subjects"].extend([BAR, ALT])
        files["storm.json"] = encode(doc)
    wait = "import {waitFace} from './grasp_action.mjs';\n"
    install(
        files,
        "perch_shore.mjs",
        [
            ("import assert", wait + "import assert"),
            (
                "const face = faces(h.seed, id === guard ? 'guard' : 'second');",
                "const face=waitFace(h.seed,id===guard?'guard':'second',member(id).actor.p.cls);",
            ),
        ],
    )
    install(
        files,
        "vigil_response.mjs",
        [
            ("import assert", wait + "import assert"),
            (
                "const order = rejoinOrder(b.order, faces(h.seed, 'second'), member(W).actor.p.stat[1]);",
                """const relief=situation.grasp.guard;
    const rider=member(relief?'cleric':W).actor;
    const order = rejoinOrder(b.order,waitFace(h.seed,relief?'guard':'second',rider.p.cls),rider.p.stat[1]);
    if(relief) order.find(x=>x.role==='second').index=5;""",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            ("addWizard(actor){", "addWizard(actor,id){"),
            ("{actor,id:'wizard',point:PAD.second", "{actor,id,point:PAD.second"),
            (
                "const advantage = index === 1 && u.dodge;",
                """const advantage = index===1 && (u.dodge || u.pc&&u.hp&&u.actor.p.cls==='Barbarian') ||
      index===0&&u.pc&&u.actor.rageOn;""",
            ),
            (
                "      harm(v, sum(damage) + add, name);",
                """      let points=sum(damage)+add;
      if(v.pc&&v.actor.rageOn&&(name==='rend'||name==='crush')){
        const acid=extra?sum(damage.slice(-mult)):0;
        const physical=points-acid;
        points=acid+Math.floor(physical/2);
        record('resist',v.id,name,physical,acid,points);
      }
      harm(v,points,name);""",
            ),
            (
                "      u.insects = false;",
                """      if(u.actor.rageOn&&round>=u.rageEnd){u.actor.rageOn=false;record('expire',u.id);}
      u.insects = false;""",
            ),
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "    s.journey(crew, 'square');",
                """    s.journey(crew,'square');
    if(actor(W).rageOn)world(()=>{actor(W).rageOn=false;});""",
            ),
            (
                "import assert",
                "import {attempt,waitFace} from './grasp_action.mjs';\nimport assert",
            ),
            ("  W,\n  B,\n  H,", "  W as seat,\n  B,\n  H as guard,"),
            ("  party = [B, W],", ""),
            (
                "  const {\n    at,",
                """  const switched=h.situation.grasp.guard;
  const W=switched?guard:seat,H=switched?seat:guard,party=[B,W];
  const {
    at,""",
            ),
            (
                "  const single=",
                """  const option=attempt(h,access,W,defender,events,()=>local,()=>departed&&!back);
  const single=""",
            ),
            ("o.actorId === W && eligible()", "o.actorId === seat && eligible()"),
            (
                "assert.ok(eligible() && ctx.actorId === W);",
                "assert.ok(eligible() && ctx.actorId === seat);",
            ),
            ("point = defender.truth();", "point=option.floor();"),
            (
                "      if(id===W&&!actor",
                """      if(departed){
        const pick=find(v,lift.id);
        if(pick)return pick;
        const choice=option.decide(v,id);
        if(choice)return choice;
      }
      if(id===W&&!actor""",
            ),
            (
                "const f = faces(h.seed, 'guard'),",
                "const f=waitFace(h.seed,switched?'second':'guard',actor(H).p.cls),",
            ),
            (
                "{ role: 'guard', index: 5, total: f + mod }",
                "{role:'guard',index:switched?4:5,total:f+mod}",
            ),
            (
                "adapters: [defender.claim,",
                "adapters:[...option.adapters,defender.claim,",
            ),
            ("    eligible,", "    rider:W,eligible,"),
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "  const marks =",
                """  const member=id=>s.party.actors.find(x=>x.id===id).actor;
  const budget=()=>[member(B).inspire,member(W).rages];
  const before=budget();
  const rider=v.rider;
  const marks =""",
            ),
            (
                "        rankEligible: false,",
                """        rankEligible:false,grasp:{rider,before,after:budget(),role:member(rider).p.cls,
          modifier:member(rider).p.mod.Athletics,dc:19},""",
            ),
            (
                "  const agree = s.view(W)",
                """  if(rider!==W){
    const moment=s.session.now;
    s.sceneTurn(rider,t=>t.attempts.find(q=>q.adapterId==='give'&&q.channel==='free'&&q.item==='B6-gem'&&q.target===W));
    assert.ok(s.session.position('B6-gem').holder===W&&s.session.now===moment);
  }
  const agree = s.view(W)""",
            ),
            (
                "b.addWizard(s.party.actors.find((u) => u.id === W).actor);",
                "b.addWizard(member(rider),rider);",
            ),
        ],
    )
    return seal(out, files)
