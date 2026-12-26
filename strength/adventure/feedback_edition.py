"""Expose a per-person outcome only after a completed attempt in the current 2D edition."""

from pathlib import Path
import tempfile

from . import respite_edition as current
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import verify_bundle, encode

PARENT = "9a8cabf169c7150253ca3c94d857fab9186009d4350e0c29f9fad4c0994f2fb7"


def apply(files):
    def edit(name, *pairs):
        install(files, name + ".mjs", pairs)

    files["respite_feedback.mjs"] = (HERE / "respite_feedback.mjs").read_bytes()
    edit(
        "storm",
        (
            "import {evacuation}",
            "import {feedback} from './respite_feedback.mjs';\nimport {evacuation}",
        ),
        (
            "seed=1,collapseRound=undefined,",
            "seed=1,personal='known',kit='rogue',collapseRound=undefined,",
        ),
        (
            "const fireAt=28806,",
            """check(['rogue','warlock'].includes(kit)&&(!tools?kit==='rogue':true),'unavailable tool bearer');
  const response=feedback(personal);
  const fireAt=28806,""",
        ),
        (
            "if(i===3&&tools){equipment.push({id:'rogue-tools',kind:'item',holder:id});",
            "if(id===kit&&tools){equipment.push({id:'rogue-tools',kind:'item',holder:id});",
        ),
        (
            "return {at:zone,turn:t?",
            "return {at:zone,lastCheck:response.personal(id),sameAttempt:response.here(id),stillHidden:personal==='known'?hidden.has(id):null,turn:t?",
        ),
        (
            "if(!leaseFor(o.actorId)||!o.visible.cover||alarm||sensingGap)",
            "if(hidden.has(o.actorId)||!leaseFor(o.actorId)||!o.visible.cover||alarm||sensingGap)",
        ),
        (
            "(ctx,{payload})=>{if(payload.roll.passed)hidden.set",
            """(ctx,{payload})=>{
    response.record(ctx.actorId,'hide',at(ctx.actorId),payload.roll.passed,clock());
    if(payload.roll.passed)hidden.set""",
        ),
        (
            "(ctx,{payload})=>{if(payload.passed)unlocked=true;",
            """(ctx,{payload})=>{
      response.record(ctx.actorId,'unlock',at(ctx.actorId),payload.passed,clock());
      if(payload.passed)unlocked=true;""",
        ),
        ("day=extension?.bind({store,", "day=extension?.bind({store,response,"),
        (
            "apply(ctx){day?.moved(ctx.actorId);if(ctx.attempt.to==='rest-stop'",
            """apply(ctx){
    // The hours-long shared road leg is a new approach in the open.
    hidden.delete(ctx.actorId);day?.moved(ctx.actorId);if(ctx.attempt.to==='rest-stop'""",
        ),
        (
            "return {at:clock(),fireAt,nightAt,seed,relief:",
            "return {at:clock(),fireAt,nightAt,seed,feedback:response.report(),relief:",
        ),
        (
            "return Object.freeze({party,session,runFire,",
            """return Object.freeze({party,session,pauseAttempts:()=>{
      missing('Observation stopped at retry limit; next attempt not evaluated');
    },runFire,""",
        ),
    )
    edit(
        "storm_cove",
        ("vision.visit(id,zone);", "h.response.visit(id,zone);vision.visit(id,zone);"),
        (
            "(_ctx,{payload})=>{if(payload.passed)padlockPicked=true;",
            """(ctx,{payload})=>{
      h.response.record(ctx.actorId,'pick-passage',at(ctx.actorId),payload.passed,clock());
      if(payload.passed)padlockPicked=true;""",
        ),
    )
    edit(
        "horizon_policy",
        (
            "turn,action,find,path,when,pending,report",
            "turn,action,find,path,when,pending,perform,report",
        ),
        (
            "!turn(id,when('hide',d=>d.channel==='bonus'))",
            "!perform(id,'hide','bonus')",
        ),
    )
    # The initial kit can be assigned to another real member only before
    # seeing a check. No replacement of the scout's skills or bonus action.
    policy = files["storm_cove_policy.mjs"].decode()
    old = policy[
        policy.index(
            "  turn(scout,when('hide'", policy.index("  const toolRoute=")
        ) : policy.index("  if(takeSecond&&!s.view(")
    ]
    edit(
        "storm_cove_policy",
        (
            "import {walkLeg}",
            "import {decisions} from './respite_feedback.mjs';\nimport {walkLeg}",
        ),
        (
            "finish=true,fire={}",
            "finish=true,fire={},lead='rogue',feedbackStyle='known',observationLimit=32",
        ),
        (
            "  const action=(id,adapter,match)=>{",
            """  if(!['rogue','warlock'].includes(lead))throw Error('unsupported lock lead');
  const perform=decisions(s,turn,find,feedbackStyle,observationLimit);
  const action=(id,adapter,match)=>{""",
        ),
        (
            "    turn(scout,when('hide',d=>d.channel==='bonus'));",
            "    if(!perform(scout,'hide','bonus'))return false;",
        ),
        (
            "turn,action,when,find,path,pending,report:",
            "turn,action,when,find,path,pending,perform,report:",
        ),
        ("const toolRoute=owns(scout,", "const toolRoute=owns(lead,"),
        (
            "    turn(id,when('hide',d=>d.channel==='main'));",
            "    if(!perform(id,'hide','main'))return end();",
        ),
        (
            old,
            """  if(!toolRoute||!perform(lead,'hide',lead==='rogue'?'bonus':'main'))return end();
  if(!path(lead,'B1','B2','B5-lock')||!perform(lead,'pick-passage'))return end();
  turn(lead,when('open-passage',d=>d.channel==='free'));
  if(!path(lead,'B6-entry','B6-cover','B6-door')||!perform(lead,'unlock'))return end();
  if(!path(lead,'B6-room'))return end();
  turn(lead,v=>find(v,'stow',d=>d.item==='rogue-tools'&&d.channel==='free')??find(v,'take',d=>d.item==='B6-gem'));
  if(!owns(lead,'B6-gem')||!path(lead,'B6-door','B6-cover','B6-entry','B5-lock','B2','B1','cove'))return end();
  if(lead!==scout){
    turn(lead,when('give',d=>d.item==='B6-gem'&&d.target===scout));
    if(!owns(scout,'B6-gem'))return end();
  }
""",
        ),
    )
    edit(
        "respite_watch",
        (
            "path,owns,pending,scout,intent,caster",
            "path,owns,pending,scout,intent,caster,perform",
        ),
        (
            "turn(scout,when('hide',d=>d.channel==='bonus'));",
            "if(!perform(scout,'hide','bonus'))return false;",
        ),
    )
    edit(
        "storm_cove_policy",
        ("pending,scout,intent,caster});", "pending,scout,intent,caster,perform});"),
    )


def build(work, base=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "need an external directory")
    prior = current.build(work, base)
    sources = verify_bundle(prior, PARENT)
    files = {n: (prior / n).read_bytes() for n in sources}
    apply(files)
    raw = (HERE / "respite_run.mjs").read_bytes()
    require(
        sha(raw) == "2d99fb59abe3557ad055b493ca771e22a53b095e9f59d94aea703a0cca755888",
        "day verifier changed",
    )
    files["verify.mjs"] = raw
    files["feedback_checks.mjs"] = (HERE / "feedback_checks.mjs").read_bytes()
    install(
        files,
        "verify.mjs",
        [
            (
                "import assert from",
                "import {verifyFeedback} from './feedback_checks.mjs';\nimport assert from",
            ),
            (
                "return {seed:world.seed,label,rankEligible:",
                "return {...verifyFeedback(game,r,world,policy,events),seed:world.seed,label,rankEligible:",
            ),
        ],
    )
    manifest = encode({k: sha(v) for k, v in files.items()})
    target = work / sha(manifest)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=work) as scratch:
            out = Path(scratch) / "child"
            for name, raw in files.items():
                write(out / name, raw)
            write(out / "manifest.json", manifest)
            out.rename(target)
    verify_bundle(prior, PARENT)
    verify_bundle(target, target.name)
    return target
