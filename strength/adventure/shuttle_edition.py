"""A declared two-pass evacuation. Patch a child of the fixed cargo study."""

from . import shore_cargo as source
from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle


def bind(files):
    files["shuttle_dock.mjs"] = (HERE / "shuttle_dock.mjs").read_bytes()
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {bindCare}",
                "import {bindShuttle} from './shuttle_dock.mjs';\nimport {bindCare}",
            ),
            (
                "const relief=bindReturn(h,rally,{step,shore,",
                """const shuttle=bindShuttle(h,{step,world,current:()=>battle,rally});
  rally.gate(shuttle.canSend);
  const relief=bindReturn(h,rally,{step,shore,shuttle,""",
            ),
            (
                "    for (let k = 0; k < budget; k++) {",
                """    const guard=shuttle.seat();
    const sequence=b.order.flatMap(d=>d.role==='Darkmantles'?b.foes.slice(1).map(()=>d):[d]);
    const idx=sequence.findIndex(d=>d.total<guard.total);
    order.splice(idx===-1?order.length:idx,0,{id:escort,behind:true});
    for (let k = 0; k < budget; k++) {""",
            ),
            (
                "        const inbound=u.pc&&u.escaped&&relief.start(s,u);",
                """        if(u.behind){if(shuttle.scheduled())shuttle.process(s,u.id);continue;}
        const inbound=u.pc&&u.escaped&&relief.start(s,u);
        if(u.pc&&u.escaped&&!inbound&&shuttle.scheduled())shuttle.process(s,u.id);""",
            ),
            (
                "    report,rally,relief,shore,observer:",
                "    report,rally,relief,shore,shuttle,observer:",
            ),
            (
                "adapters: [...shore.adapters",
                "adapters: [...shuttle.adapters,...shore.adapters",
            ),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "    s.league.shore.finish(s);",
                "    s.league.shore.finish(s);s.league.shuttle.finish(s);",
            )
        ],
    )
    install(
        files,
        "split_rally.mjs",
        [
            (
                "  const people = () =>",
                "  let permit=()=>true;\n  const people = () =>",
            ),
            (
                "    if (due === null || trips.length",
                "    if(!permit())return;\n    if (due === null || trips.length",
            ),
            (
                "observed.team.length === 4 && owners.length",
                "observed.team.length === 4 && observed.ready.length===4 && owners.length",
            ),
            (
                "v.team.length === 4 && now.length",
                "v.team.length === 4 && v.ready.length===4 && now.length",
            ),
            (
                "    arrived,\n    refresh:",
                "    arrived,gate:f=>{permit=f;},\n    refresh:",
            ),
        ],
    )
    install(
        files,
        "split_return.mjs",
        [
            (
                "        mission.state = 'blocked';",
                "        if(mission.again)access.shuttle.collision(u);\n        mission.state = 'blocked';",
            ),
            (
                "  function waiting() {",
                "  function waiting() {\n    if(access.shuttle.waiting())return true;",
            ),
            (
                "          access.shore.arrive(id,grant,ctx.actionId);",
                """          access.shuttle.initiate(v,permits,mission,ctx.actionId);
          if(access.shuttle.scheduled())access.shuttle.receive(id,grant,ctx.actionId);
          else access.shore.arrive(id,grant,ctx.actionId);""",
            ),
            (
                "  function start(s, u) {",
                """  function start(s, u) {
    if(u.id==='wizard'&&access.shuttle.next(s,u)){
      assert.ok(mission.state==='back'&&!mission.again);
      mission.again=clock(); mission.state='outbound';
      return true;
    }""",
            ),
        ],
    )
    install(
        files,
        "harbor_check.mjs",
        [
            (
                "if(e.adapterId==='shore-pass'){",
                "if(['shore-pass','shuttle-take'].includes(e.adapterId)){",
            )
        ],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "    gestures:actions(",
                """    shuttle:{...game.league.shuttle.log(),proof:end.filter(e=>['shuttle-aid','shuttle-take'].includes(e.adapterId)||
        (e.adapterId==='give'&&e.changes.some(c=>c.at==='cove'))).map(e=>
        [e.at,e.actorId,e.adapterId,e.actionId,e.channel,e.changes.map(c=>[c.id,c.from,c.at,c.oldHolder,c.holder])])},
    gestures:actions(""",
            )
        ],
    )


def build(engines, path, uid, native):
    verify_bundle(engines / uid, uid)
    clone(engines, path, native)
    files = source.earlier.branch.trials.first.parent.reach_edition.load(engines / uid)
    bind(files)
    return seal(path, files)
