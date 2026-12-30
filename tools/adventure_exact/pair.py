"""Only the pinned 3A decision pair. Refuse other programs and unsupported boundaries."""

import sys
from pathlib import Path

from strength.adventure import light_witness, road_reuse
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.storage import ROOT

HERE = Path(__file__).parent
PARENT = "1694dcafe1fc95746f1a5f8e1da5548919ce75fb1abd7f67107da961d6811c9b"


def prepare(parent, out):
    require(
        parent.name == PARENT and not out.resolve().is_relative_to(ROOT.resolve()),
        "unbound 3A engine",
    )
    out.mkdir(exist_ok=True, parents=True)
    files = opened(parent)
    files["adventure/milestone.mjs"] = (HERE / "milestone.mjs").read_bytes()

    def edit(stem, edits):
        key = "adventure/" + stem + ".mjs"
        install(files, key, edits)
        files[key] = b"import {remember as recordBranch} from './milestone.mjs';\n" + files[key]

    def mutable(stem, before, scalars, refs=""):
        use = ",".join(filter(bool, [scalars, refs]))
        edit(
            stem,
            [
                (
                    before,
                    before
                    + "\n  recordBranch(()=>["
                    + use
                    + "],values=>{["
                    + scalars
                    + "]=values});",
                )
            ],
        )

    mutable("turn_authority", "let clock, serial = 0;", "serial", "rows")
    mutable(
        "pact_tome",
        "let access=baseAccess(),revision=0,signature=null,commit=null,book;",
        "access,revision,signature",
    )
    mutable("martial_resources", "let epoch=0;", "epoch")
    mutable("native_payments", "let epoch=0;", "epoch")
    mutable(
        "casting_inventory",
        "let revision=0,serial=0,quantitySerial=0,session=null;",
        "revision,serial,quantitySerial",
        "people,bodies,stock,creators,views,events,wizardBooks,bookOwners,reservations,evidenceTokens",
    )
    mutable("steading_guide", "let placed = null, presentation = null;", "placed,presentation")
    mutable("steading_effects", "const effects=[];let serial=0;", "serial", "effects")
    mutable("steading_pit", "const trapped = new Map();", "", "trapped")
    mutable("road_time", "let prior=null;", "prior", "zones")
    mutable("road_pair", "let phase='on watch';", "phase,wait,staging", "leg,path")
    mutable(
        "road_signal",
        "let signal=null,asked=null,reply=null,stage='wait';",
        "signal,asked,reply,stage",
    )
    mutable("road_meet", "let phase='post';", "phase", "camp,base")
    mutable(
        "damage_observation",
        "let configured=false,enabled=false,onDeclaration=null,frame=null,serial=0;",
        "configured,enabled,onDeclaration,frame,serial",
        "rows,history",
    )
    slots = ",".join(
        "this.#" + x
        for x in [
            "now",
            "nativeLane",
            "nativeSerial",
            "turnQueue",
            "ledger",
            "closed",
            "busy",
            "opportunities",
            "usedOpportunities",
            "occupied",
            "active",
            "world",
            "delivered",
            "windows",
            "counts",
            "actions",
            "worldIds",
            "faults",
            "places",
        ]
    )
    edit(
        "session",
        [
            (
                "this.#turnAuthority = turnAuthority;",
                f"""this.#turnAuthority = turnAuthority;
    recordBranch(()=>{{
      requireThat(!this.#busy && !this.#closed && this.#active.size===0 && this.#nativeLane, "need active rested party");
      return [this.#events.length,{slots}];
    }},values=>{{[this.#events.length,{slots}]=values;this.#quotes=new WeakMap();}});""",
            )
        ],
    )
    scalars = "frame,started,done,stopReason,round,alarm,recovery,mapOpened,mapUnveiled,mapReceipt,firstSeenHalt"
    key = " const medical=[];"
    edit(
        "steading_turns",
        [
            (
                key,
                key
                + f"""
 recordBranch(()=>{{
   need(!frame&&!alarm&&!stopReason&&rows.filter(r=>r.force===2).every(r=>!r.assembly&&!r.forwardWatch&&!r.released&&r.alarmAt===undefined),'branch already opened');
   return [history.length,{scalars},day,rows,pcs,knowledge,orders,gift,doors,medical,contactLog,gaps,ground];
 }},(values,next)=>{{[history.length,{scalars}]=values;variant=next;}});""",
            )
        ],
    )
    edit(
        "battle_clock",
        [
            ("      const it=battleSteps(", "      let restart; let it=battleSteps("),
            (
                "onOwnTurn:a=>ownTurns?.nativeStart(a,seconds)},true);",
                """onOwnTurn:a=>ownTurns?.nativeStart(a,seconds)},true,handler=>{restart=handler});
      recordBranch(()=>{
        must(edge.kind==='round'&&due===seconds+1&&!closed&&!receipt&&!hitFrame,'not a fresh round');
        return [seconds,hours,edge,due,restart(edge.round)];
      },s=>{
        [seconds,hours,edge,due]=s;
        closed=false;hitFrame=null;receipt=null;it=s[4].start();
        const q=it.next();must(q.value.kind==='round'&&q.value.round===edge.round,'wrong resume point');
      });""",
            ),
        ],
    )
    install(
        files,
        "runtime/standard/tier-adventure-days/trial/combat.mjs",
        [
            (
                "function* battleSteps(day,names,options={},commonClock=false){",
                "function* battleSteps(day,names,options={},commonClock=false,register=null){",
            ),
            (
                "  for(let r=1;r<=o.rounds;r++){\n    yield",
                """  if(register)register(r=>{
    const counters=[denied,turns,first,safeRounds];
    return {foes,pets,initiatives,start(){
      [denied,turns,first,safeRounds]=counters;closed=false;
      return resume(r);
    }};
  });
  return yield* resume(1);
  function* resume(startRound){
  for(let r=startRound;r<=o.rounds;r++){
    yield""",
            ),
            ("  } finally { if(!closed){", "  }\n  } finally { if(!closed){"),
        ],
    )
    return seal(out, files)


def driver(detailed=True):
    code = road_reuse.parent.posts.road_drivers.driver("field")
    a, b = code.split("while(p.active()&&now()<deadline){")
    loop, output = b.split("const x=t.result()")
    if detailed:
        output += "\n" + light_witness.TAIL.read_text()
    return (
        a.replace(
            "const {seed,scenario}=spec.q;",
            """const {seed,scenario}=spec.q;
assert.deepEqual(['default','split'].includes(scenario.variant),true);
assert.ok(scenario.localWatch===false);
const {checkpoint}=await load('milestone');
const splitAt=9509;""",
        )
        + """
function advance(end){
  while(p.active()&&now()<end){"""
        + loop.replace(
            "Math.min(deadline,now()+6", "Math.min(end,now()===splitAt?splitAt+1:now()+6"
        )
        + """
}
function finish(spec){
  advance(deadline);
  const x=t.result()"""
        + output
        + """
}
const start=performance.now();
advance(splitAt);
assert.equal(now(),splitAt);
const rewind=checkpoint(plan);
const first=performance.now();
finish(spec);
const other=structuredClone(spec),side=scenario.variant==='default'?'split':'default';
other.q.scenario.variant=other.q.window=side;
const next=performance.now();
mark=undefined;
rewind(side);
assert.equal(now(),splitAt);
finish(other);
console.log(JSON.stringify([first-start,next-first,performance.now()-next,process.memoryUsage().rss]));
"""
    )


if __name__ == "__main__":
    base, folder = map(Path, sys.argv[1:3])
    print(prepare(base, folder), flush=True)
    for k in ["detail", "speed"]:
        (folder / (k + ".mjs")).write_text(driver(k == "detail"))
