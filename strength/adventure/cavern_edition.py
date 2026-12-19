"""Install the B12 decision at a real turn in the prior scout's registered session."""

import json

from . import signal_ledger as blocks
from . import tabletop_cases as previous
from . import tabletop_edition
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

NEW = ("cavern_choice.mjs", "cavern_contact.mjs")
EDIT = (
    "wing_flight.mjs",
    "wing_form.mjs",
    "signal_scene.mjs",
    "signal_hail.mjs",
    "tabletop_sound.mjs",
    "cove_west_run.mjs",
)
PARENT = HERE / "cavern_parent.json"


def info():
    path = previous.PUBLIC / "scout.json"
    data = path.read_bytes()
    require(
        sha(data)
        == json.loads((previous.PUBLIC / "summary.json").read_bytes())["files"][
            path.name
        ],
        "stale scout",
    )
    return json.loads(data)["plan"][1]


def prior():
    x = previous.parent()["programs"]
    out = {}
    for m, src, native, uid, _ in info():
        pack = tabletop_edition.manifest(x[src], "scout")
        require(digest(pack) == uid, "changed parent")
        out[uid] = pack
    return out


def export(src):
    uid = info()[0][3]
    return blocks.block(
        [encode({n: (src / uid / n).read_text(encoding="utf8") for n in EDIT})]
    )


def apply(files):
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    install(
        files,
        "wing_form.mjs",
        [
            (
                "if(wizard||state.on||!ready",
                "if(wizard||(state.on&&!h.situation.cavern)||!ready",
            ),
            (
                "if(state)leaseFor(W).movement=60;",
                "if(state&&!state.on)leaseFor(W).movement=60;",
            ),
        ],
    )
    # Commit the direction at the landing action, before the next
    # enumeration. A free warning must never unlock leftover movement.
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "const marks=marker(h,form.active,()=>i,course);",
                """const marks=marker(h,form.active,()=>i,{land(step){
        course.land(step);
        if(step.to[2]===5)direction=1;
      }});""",
            )
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {navigator}",
                "import {response}from './cavern_contact.mjs';\nimport {navigator}",
            ),
            (
                "  const seenNow =",
                """  const mind=response(h,form,watch,()=>i,()=>pointAt(i,true),()=>direction,()=>{direction=1;},()=>!!picture);
  const seenNow =""",
            ),
            (
                "    if(alert.active()){relief.passing();return alert.cross();}",
                """    if(alert.active()){relief.passing();return alert.cross();}
    if(join)relief.passing();""",
            ),
            (
                "      i += direction; if(!alert.active())course.leg(ctx.actionId,i);",
                """      i += direction;if(!alert.active()&&direction===-1)course.leg(ctx.actionId,i);
      mind.traverse(i,p.feet,guards);""",
            ),
            (
                "        lookout:check.report(),",
                "        deep:mind.read(),contact:relief.front(),lookout:check.report(),",
            ),
            (
                "    if (!join.first) {\n      s.session.advanceTo(s.session.nextOwnTurnAt(W));",
                """    relief.startDeep(s,clock());
    if (!join.first) {
      s.session.advanceTo(s.session.nextOwnTurnAt(W));""",
            ),
            (
                "            if(i===2&&marks.cells.length===4){",
                """            const choice=mind.act(v);
            if(choice)return choice;
            if(i===2&&marks.cells.length===4){""",
            ),
            (
                "            if(i===45&&direction===1)return;",
                "            if(i===45&&direction===1)return mind.act(v,true);",
            ),
            (
                "v.attempts.find(x=>x.adapterId===move.id)??v.attempts.find(x=>x.adapterId==='dash');",
                "v.attempts.find(x=>x.adapterId===move.id)??v.attempts.find(x=>x.adapterId==='dash')??mind.act(v,true);",
            ),
            (
                "         if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));",
                """         relief.approach(s,mind.call());
         if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));""",
            ),
            (
                "      if(a.hp&&form.active())assert.equal(marks.cells.length,4);\n      assert.ok(picture && picture.at === join.at + 6);",
                """      if(a.hp&&form.active())assert.equal(marks.cells.length,picture?4:0);
      if(!picture)assert.ok(mind.read().records.some(x=>x.rise));
      else assert.equal(picture.at,join.at+6);""",
            ),
            (
                "      if (watch.visible(i)) return finish('pursued');",
                """      if (watch.visible(i)) return finish('pursued');
      if(mind.call()?.guards.some(([k,d])=>k==='vault-assassin/0' && d<=mind.call().range))h.situation.lookout.infer='positive';""",
            ),
            (
                "      fly(cove, false);",
                "      relief.approach(s,mind.call());fly(cove, false);",
            ),
            (
                "        if(check.close(s,i)){",
                "        if(target===cove)relief.approach(s,mind.call());\n        if(check.close(s,i)){",
            ),
            (
                "      assert.ok(use('wing-revert'));",
                "      relief.cover(s);assert.ok(use('wing-revert'));",
            ),
            (
                "adapters: [...relief.adapters,",
                "adapters: [...mind.adapters,...relief.adapters,",
            ),
        ],
    )
    install(
        files,
        "tabletop_sound.mjs",
        [
            (
                "  function publicEvent(kind, at)",
                """  function depth(at,call) {
    if(!observations.some(e=>e.kind==='battle'))publicEvent('battle',at);
    if(call&&call.home<=call.range&&!observations.some(e=>e.kind==='request'))
      observations.push({kind:'request',at:call.at,public:false});
  }
  function publicEvent(kind, at)""",
            ),
            ("    begin,\n    attack,", "    depth,begin,\n    attack,"),
        ],
    )
    install(
        files,
        "signal_scene.mjs",
        [
            (
                "  function begin(s) {\n    start = s.session.audit().length;",
                """  let pre=null;
  function startDeep(s,at){start=s.session.audit().length;pre=at;radio.depth(at,null);}
  function approach(s,call){
     if(pre===null)return;
     radio.depth(pre,call);
     // Only go as far as the measured meeting place. No blind search
     // under the pirates while the other person's turn is running.
     if(at(R)!==zones[M]&&!home(S)&&radio.choose().canGo)aid.act(s);
  }
  function front(){return pre===null?null:{at:pre,aid:aid.read(),news:radio.read(),site:at(R),slots:[...actor(R).slots]};}
  function begin(s) {
    if(pre===null)start=s.session.audit().length;""",
            ),
            (
                "    clash:radio.attack,prepare:",
                "    startDeep,approach,front,clash:radio.attack,prepare:",
            ),
        ],
    )
    install(
        files,
        "signal_hail.mjs",
        [
            (
                "      assert.equal(at(friend), 'cove');",
                """      const k=zones.indexOf(at(friend));
      assert.ok(k>=M);
      const actual=rule.walk(track.slice(Math.min(i,k),Math.max(i,k)+1)).feet;""",
            ),
            (
                "...receipt(friend, reach <= radius",
                "...receipt(friend, actual <= radius",
            ),
            ("        feet: reach,", "        feet: actual,"),
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  const later=rescue&&escape.status==='down'?",
                "  const later=rescue&&escape.status==='down'&&route.course.book.stamp?",
            )
        ],
    )
    return files


def manifest(before):
    (blob,) = blocks.values(PARENT.read_bytes())
    files = {n: v.encode() for n, v in blob.items()}
    require(
        set(files) == set(EDIT) and all(sha(v) == before[n] for n, v in files.items()),
        "unbound source",
    )
    return {**before, **{n: sha(v) for n, v in apply(files).items()}}


def build(src, uid, dest):
    parent = verify_bundle(src / uid, uid)
    app = seal(dest, apply({n: (src / uid / n).read_bytes() for n in parent}))
    require(digest(manifest(parent)) == app.name, "different bundle")
    return app
