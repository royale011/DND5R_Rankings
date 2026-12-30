"""2D: a new active-log branch, leaving the previous view/grid experiments intact."""

from . import aid_continuation as after
from . import aid_edition as base
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE
from .validation import verify_bundle

PARENTS = {
    "Warlock": "65ccd1f14054f850971881a0b4b8509a4c3b7f5a969ef6a2f71f3e2839b9fa8c",
    "Ref": "b926358a2da21e4625ca1a1d8926713830017dede2c5c93275e88eafb00a55ab",
}


def instrument(files):
    for key in ("course_notes.mjs", "course_check.mjs"):
        files[key] = (HERE / key).read_bytes()
    files[
        "horizon_map.mjs"
    ] += b"\nexport const actualStep=(from,to)=>delta(coords.get(from),coords.get(to));\n"
    install(
        files,
        "cove_eye.mjs",
        [
            (
                "import {segments,",
                "import {logCourse} from './course_notes.mjs';\nimport {actualStep,segments,",
            ),
            ("const log=[];", "const log=[];let course=null,reading=null;"),
            (
                "sensor={at:clock(),until:clock()+3600,id:ctx.actionId,index:0,status:'active'};",
                """sensor={at:clock(),until:clock()+3600,id:ctx.actionId,index:0,status:'active'};
      course=logCourse({actor,origin:at(actor),source:ctx.actionId,started:clock(),expires:sensor.until,maxStep:30});""",
            ),
            (
                "channelFree(actor,'bonus')?[{channel:'bonus'}]:[]",
                "channelFree(actor,'bonus')?[true,false].map(record=>({channel:'bonus',record})):[]",
            ),
            (
                "log.push(rec);",
                """log.push(rec);
      const {record}=ctx.attempt;
      course.advance({who:ctx.actorId,id:rec.id,at:rec.at,record,blocked:obstructed,feet:step.feet,
        displacement:record&&!obstructed?actualStep(step.from,step.to):null});""",
            ),
            (
                "finish('visualized');",
                "reading=course.seal({who:actor,id:picture.id,at:picture.at});\n      finish('visualized');",
            ),
            (
                "report:()=>structuredClone({direction,sensor,picture,log})",
                "recorded:id=>id===actor?reading:null,\n    report:()=>structuredClone({direction,sensor,picture,log,course:course?.read()??null})",
            ),
            (
                "scoutByEye(s,{turn,action,find})",
                "scoutByEye(s,{turn,action,find,notes})",
            ),
            (
                "for(let i=0;i<segments.length+2;i++){",
                """let leg=0;
  require(notes==='active'||notes==='view'||Number.isSafeInteger(notes)&&notes>0,'invalid notes policy');
  for(let i=0;i<segments.length+2;i++){""",
            ),
            (
                "if(!turn(actor,v=>find(v,'cast:'+eye)??find(v,'guide-eye')))return false;",
                """if(!turn(actor,v=>{
      const cast=find(v,'cast:'+eye);
      if(cast)return cast;
      const active=notes!=='view'&&notes!==leg+1;
      const d=find(v,'guide-eye',x=>x.record===active);
      if(d)leg++;
      return d;
    }))return false;""",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "import {layout,checkpoint",
                "import {bindTransfer} from './course_notes.mjs';\nimport {layout,checkpoint",
            ),
            (
                "const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id);",
                """const relay=bindTransfer(h,vision,'project:actively-recorded-displacement');
    const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id)??
      relay.resolve(id,'cove','B13-entry',offset,rules[DD].row.range.distance.amount);""",
            ),
            ("...vision.adapters],study:", "...vision.adapters,relay.send],study:"),
            (
                "survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?{basis:'seen-via-eye'}:null)",
                "survey:briefings.get(id)?.itinerary??(vision.itinerary(id)?{basis:'seen-via-eye'}:relay.heard(id))",
            ),
            (
                "plans:table.report(),eye:",
                "plans:table.report(),relay:relay.report(),eye:",
            ),
            (
                "['clear','rockfall'].includes(landing)",
                "['clear','rockfall','late'].includes(landing)",
            ),
            (
                "landing==='rockfall'||pcIds.some",
                "['rockfall','late'].includes(landing)||pcIds.some",
            ),
        ],
    )
    # A conditional promise is useful before the rest, but never authorises
    # an actual cast. Both quotes are rechecked in the live native party.
    install(
        files,
        "horizon_policy.mjs",
        [
            ("function plan(id){", "function capacity(id){"),
            (
                "if(!routeFor(id)||!snap.state.prepared.includes(spell)",
                "if(!snap.state.prepared.includes(spell)",
            ),
            (
                "return [{to:'rogue',zone,offer:plan(id)}];",
                """const ability=capacity(id);
    return [{to:'rogue',zone,offer:routeFor(id)?ability:null,conditional:zone===plaza&&!!ability}];""",
            ),
            (
                "const {zone,offer}=ctx.attempt;\n      return present(ctx.actorId,zone)&&same(offer,plan(ctx.actorId))?",
                """const {zone,offer,conditional}=ctx.attempt, ability=capacity(ctx.actorId);
      return present(ctx.actorId,zone)&&same(offer,routeFor(ctx.actorId)?ability:null)&&conditional===(zone===plaza&&!!ability)?""",
            ),
            (
                "action:ctx.actionId,offer}",
                "action:ctx.actionId,offer,conditional:ctx.attempt.conditional}",
            ),
            ("n.id==='warlock'&&n.offer", "n.id==='warlock'&&n.conditional"),
            (
                "to:'rogue',zone,offer:routeFor(id)?",
                "to:'rogue',listeners:['rogue','wizard'],zone,offer:routeFor(id)?",
            ),
        ],
    )
    install(
        files,
        "cove_scout.mjs",
        [
            (
                "['standard','locks','recon']",
                "['standard','locks','recon','keep-door']",
            ),
            (
                "['keep','survey','report','eye','coordinate','protect']",
                "['keep','survey','report','eye','coordinate','protect','team']",
            ),
            (
                "if(window==='long-rest'&&opening==='locks')",
                "if(window==='long-rest'&&opening==='keep-door')choice=['Magic Missile',knock];\n  if(window==='long-rest'&&opening==='locks')",
            ),
            (
                "['coordinate','protect'].includes(study)",
                "['coordinate','protect','team'].includes(study)",
            ),
            (
                "if(!survey&&ordinary.includes(door))",
                "if(!survey&&(ordinary.includes(door)||(study==='team'&&promised)))",
            ),
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [
            (
                "finish=true,fire={},lead=",
                "finish=true,notes='active',tell=true,consult=true,fire={},lead=",
            ),
            (
                "if(takeSecond&&intent!=='same'&&!action('warlock','offer-return-plan'))return end();",
                """if(takeSecond&&intent!=='same'){
    if(!consult)s.session.advanceTo(s.session.now+6);
    else if(!action('warlock','offer-return-plan'))return end();
  }""",
            ),
            (
                "else takeSecond=scoutByEye(s,{turn,action,find});",
                """else {
      takeSecond=scoutByEye(s,{turn,action,find,notes});
      if(takeSecond&&find(s.view('wizard'),'explain-course')){
        if(tell)action('wizard','explain-course');
        else s.session.advanceTo(s.session.now+6);
      }
    }""",
            ),
        ],
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {observe}",
                "import {verifyCourse} from './course_check.mjs';\nimport {observe}",
            ),
            (
                "if(!world.survey)assert.ok(role==='wizard'&&coveDay.eye.picture?.at<at",
                "assert.equal(world.survey,false);\n    assert.ok((role==='wizard'||role==='warlock'&&coveDay.relay?.received<at)&&coveDay.eye.picture?.at<at",
            ),
            (
                "handover:verifyHandover(",
                "route:verifyCourse({game,r,world,policy,events,actions,spells,prep,hash}),handover:verifyHandover(",
            ),
        ],
    )


def build(work, prior, arm):
    require(arm in PARENTS, "unknown paired seat")
    files = {k: (prior / k).read_bytes() for k in verify_bundle(prior, PARENTS[arm])}
    instrument(files)
    return base.seal(work, files)


def cold(work):
    _, cases = base.build(work)
    return {
        a: build(work, after.extend(work, cases["seat", a], a), a) for a in base.ARMS
    }
