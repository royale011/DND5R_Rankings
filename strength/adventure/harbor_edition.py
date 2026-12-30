"""2D current task. Nightfall closes extraction; the same world runs delivery."""

import json
from pathlib import Path

from . import aid_edition as sealed
from . import course_edition, return_clock
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

CARD = HERE / "respite-card.md"
ORIGINAL = HERE / "respite-card-20261213.md"
LEGACY = "bce056fd3916e0ad8bed36165503a2d08f09e8b589666bcff8cb6b2144f590c5"
SOURCE = "5etools-src/data/adventure/adventure-drde-bts.json"
PARENTS = return_clock.PARENTS


def check_inputs():
    entries = json.loads((ROOT / SOURCE).read_bytes())["adventureData"][0]["data"][1][
        "entries"
    ]
    require(
        digest(entries[8]) == return_clock.SOURCE and entries[8]["page"] == 138,
        "review Before the Storm",
    )
    require(sha(ORIGINAL.read_bytes()) == LEGACY, "pressure card changed")
    return {"path": CARD.relative_to(ROOT).as_posix(), "sha256": sha(CARD.read_bytes())}


def session(files):
    # Only the new 2D bundle admits a delivery phase. Once open, neither new
    # travel nor another rest can be quoted, even by a custom controller.
    install(
        files,
        "session.mjs",
        [
            (
                "// Authority-side kernel.",
                "import {returning,atVillage} from './harbor.mjs';\n// Authority-side kernel.",
            ),
            (
                "  #deadline;",
                """  #deadline;
  #home=false;
  #canSettle(){
    if(this.#closed)return null;
    return returning(this.#events,this.#verification.times.nightfall,this.#active.values(),this.#positions());
  }
  canDeliver(){return !this.#closed&&(this.#home||this.#canSettle()!==null);}
  finishDelivery(){
    if(!this.#home||this.#closed)return;
    requireThat(!this.#active.size,'in-flight action at delivery close');
    this.#deadline={at:this.#now,sourceRef:this.#verification.deadline.sourceRef};
    this.advanceTo(this.#now);
  }""",
            ),
            (
                "return data({kind: 'proposal', observation, attempts});",
                "return data({kind:'proposal',observation,attempts:this.#closed?[]:this.#home?attempts.filter(d=>atVillage(this.position(actorId).at,d)):attempts});",
            ),
            (
                "  #plan(actorId, adapter, attempt, own) {",
                """  #plan(actorId, adapter, attempt, own) {
    requireThat(!this.#closed&&(!this.#home||atVillage(this.position(actorId).at,attempt)),'not a village delivery action');""",
            ),
            (
                "if (!this.#closed && t === this.#deadline?.at) {",
                """if(!this.#home&&!this.#closed&&t===this.#deadline?.at){
          const allowed=this.#canSettle();
          if(allowed!==null){
            this.#deadline=null;
            this.#home=true;
            for(const a of this.#active.values())if(!allowed.has(a.id))this.#cancel(a,'nightfall',this.#verification.sourceRef);
          }
        }
        if (!this.#closed && t === this.#deadline?.at) {""",
            ),
        ],
    )


def task(files):
    install(
        files,
        "card_contracts.mjs",
        [
            (
                "part('vane',35,ever(all(before('nightfall'),...['B6-gem','B13-gem'].map(g=>all(at(g,'vane'),S(g,'mount','installed')))))))",
                """part('vane',35,all(...['B6-gem','B13-gem'].map(g=>all(S(g,'cove-return','on-time'),at(g,'vane'),S(g,'mount','installed'))))))""",
            ),
            (
                "const reusable=",
                """export const pressure=freeze({...cards['2D'],sourceRef:'strength/adventure/respite-card-20261213.md',
 parts:[cards['2D'].parts[0],part('vane',35,ever(all(before('nightfall'),...['B6-gem','B13-gem'].map(g=>all(at(g,'vane'),S(g,'mount','installed'))))))]});
const reusable=""",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "observes:fields,propose:",
                "observes:['storm-world','journey'].includes(id)?[...fields,'cove-return']:fields,propose:",
            ),
            (
                "import {cardContracts}",
                "import {embark,land} from './harbor.mjs';\nimport {cardContracts,pressure}",
            ),
            (
                "...gems.map(id=>observed(id,'mount','loose'))",
                "...gems.flatMap(id=>[observed(id,'mount','loose'),observed(id,'cove-return','pending')])",
            ),
            (
                "at('mayor')==='square'&&clock()<nightAt?",
                "at('mayor')==='square'&&(clock()<nightAt||session.canDeliver())?",
            ),
            (
                "},resolve(ctx){return {ok:true,apply:true,effects:[moveEffect([ctx.actorId],at(ctx.actorId),ctx.attempt.to)]};},",
                """},begin:ctx=>embark(ctx,nightAt),resolve(ctx){return {ok:true,apply:true,effects:[moveEffect([ctx.actorId],at(ctx.actorId),ctx.attempt.to),...land(ctx,session.audit(),nightAt)]};},""",
            ),
            (
                "atTime>=clock()&&atTime<nightAt",
                "atTime>=clock()&&(atTime<nightAt||session.canDeliver())",
            ),
            (
                "cardAssessment:evaluateObjectives(session,cardContracts['2D'],{missing:coverageGaps}),",
                """cardAssessment:evaluateObjectives(session,cardContracts['2D'],{missing:coverageGaps}),
      pressure:evaluateObjectives(session,pressure,{missing:coverageGaps}),""",
            ),
            (
                "session.advanceTo(Math.max(clock(),nightAt));return result();",
                "session.advanceTo(Math.max(clock(),nightAt));session.finishDelivery();return result();",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "restore both eyes before nightfall",
                "leave the cove with both eyes before nightfall, then restore the vane",
            )
        ],
    )
    policy = "storm_cove_policy.mjs"
    body = files[policy].decode()
    a = body.index("  if(carrier!==scout){")
    b = body.index("  return end();\n}", a)
    install(
        files,
        policy,
        [
            (
                "import {handover}",
                "import {homeward} from './harbor_policy.mjs';\nimport {handover}",
            ),
            (
                "returnDelay=0,carrier=",
                "returnDelay=0,cargo='together',installCount=2,carrier=",
            ),
            (
                "if(typeof buy!=='boolean'",
                "if(![0,1,2].includes(installCount)||typeof buy!=='boolean'",
            ),
            (
                "return r.at<night&&!r.alarm",
                "return (r.at<night||s.session.canDeliver())&&!r.alarm",
            ),
            (
                "s.session.nextOwnTurnAt(id)>=night",
                "s.session.nextOwnTurnAt(id)>=night&&!s.session.canDeliver()",
            ),
            (
                body[a:b],
                """  homeward(s,{scout,carrier,mode:cargo,turn,find,owns,travel,move,delay:returnDelay,install,limit:installCount});
""",
            ),
        ],
    )


def scenario(work, parent, stamp):
    require(
        parent.name == stamp
        and parent.parent == work
        and not work.is_relative_to(ROOT),
        "use sibling bundles in external work",
    )
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, stamp)}
    binding = json.loads(files["storm.json"])
    require(binding["card"]["sha256"] == LEGACY, "unexpected source")
    binding["card"] = check_inputs()
    binding["pressure"] = {
        "path": ORIGINAL.relative_to(ROOT).as_posix(),
        "sha256": LEGACY,
    }
    files["storm.json"] = encode(binding)
    for name in ("harbor.mjs", "harbor_check.mjs", "harbor_policy.mjs"):
        files[name] = (HERE / name).read_bytes()
    session(files)
    task(files)
    install(
        files,
        "verify.mjs",
        [
            (
                "import {verifyCourse}",
                "import {delivery} from './harbor_check.mjs';\nimport {carriers} from './harbor_policy.mjs';\nimport {verifyCourse}",
            ),
            (
                "r.at>=nightAt&&end.every(e=>e.at<nightAt)",
                "r.at>=nightAt&&end.every(e=>e.at<=r.at)",
            ),
            (
                "assert.equal(e.actorId,policy.carrier??'rogue');",
                """assert.equal(e.actorId,carriers('rogue',policy.carrier??'rogue',policy.cargo??'together').home[Number(id==='B13-gem')]);""",
            ),
            ("a.at<=home[0].startedAt&&", "a.at<=e.at&&"),
            (
                "if(vane.value!==null)assert.equal(vane.value,installed.every(x=>x!==null));",
                "const port=delivery({r,events,party,installed,policy,hash});",
            ),
            ("route:verifyCourse(", "port,route:verifyCourse("),
        ],
    )
    return sealed.seal(work, files)


def build(work):
    work = Path(work).resolve()
    branches = course_edition.cold(work)
    return {a: scenario(work, d, PARENTS[a]) for a, d in branches.items()}
