"""The live rescue objective. Retain exact reproduction of the old pressure cases."""

import json
from pathlib import Path
import tempfile
from . import horizon_edition as parent
from .cove_eye_edition import install
from .horizon_staff import PARENT
from .live_pilot import HERE, ROOT, write, sha
from .field_profiles import require
from .validation import encode, verify_bundle

CARD = HERE / "respite-card-20261213.md"
SOURCE = "strength/adventure/respite-card.md"


def configure(files):
    def change(name, *pairs):
        install(files, name + ".mjs", pairs)

    def splice(a, b, body):
        src = files["storm.mjs"].decode()
        require(
            src.count(a) == src.count(b) == 1 and src.index(a) < src.index(b),
            "fire edition drift",
        )
        change("storm", (src[src.index(a) : src.index(b)], body))

    # Keep all prior contracts byte-addressable. A safe arrival requires both
    # the event and a currently living beneficiary at safety.
    change(
        "card_contracts",
        (
            "One fire, distinct victims, actual positions and initiative; variable collapse.",
            "Actual living arrivals; no authored collapse.",
        ),
        (
            "safeArr(p,'fire-safe',before('collapse'),S(p,'vitality','alive'))",
            "all(safeArr(p,'fire-safe',S(p,'vitality','alive')),at(p,'fire-safe'),S(p,'vitality','alive'))",
        ),
        ("const reusable=", f"cards['2D'].sourceRef='{SOURCE}';\nconst reusable="),
    )
    change(
        "storm",
        (
            "import {lookouts}",
            "import {evacuation} from './respite_watch.mjs';\nimport {lookouts}",
        ),
        (
            "seed=1,collapseRound=3,",
            "seed=1,collapseRound=undefined,observationRounds=12,loadsPerFire=2,",
        ),
        (
            "[2,3,4,10].includes(collapseRound)",
            "collapseRound===undefined&&Number.isSafeInteger(observationRounds)&&observationRounds>=1&&observationRounds<=120&&[1,2,3].includes(loadsPerFire)",
        ),
        ("nightfall>collapseRound*6", "nightfall>(observationRounds+1)*6"),
        ("collapse:fireAt+collapseRound*6,nightfall:nightAt", "nightfall:nightAt"),
        (
            "},{at:fireAt+collapseRound*6,adapterId:system.id,event:'collapse',sourceRef:REF}",
            "}",
        ),
        (
            "fireState:()=>({fireDone,waterActive})",
            "loadsPerFire,fireState:()=>({fireDone,waterActive}),putOut:id=>{fireOut=flames.douse(id);}",
        ),
        (
            "return {at:clock(),fireAt,nightAt,seed,collapseRound,",
            "return {at:clock(),fireAt,nightAt,seed,relief:structuredClone(relief),",
        ),
        (
            "function runFire({policy=rescuePolicy,skip=[]}={})",
            "function runFire({policy=rescuePolicy,skip=[],decline=false}={})",
        ),
        ("let order=null;", "let order=null,relief=null;"),
        (
            "const commonerFace=",
            """if(decline){
      check(decline===true&&!helped,'invalid refusal');
      session.schedule({at:clock(),adapterId:system.id,event:'abandon',sourceRef:ref('ashes')});
      session.advanceTo(clock());
      relief={...evacuated(),at:clock(),state:'declined'};
      missing('Refusal consequences fixed by the chapter; time until the village recovers is unknown');
      return result();
    }
    const commonerFace=""",
        ),
        (
            "for(let round=1;round<=collapseRound;round++)for",
            "for(let round=1;round<=observationRounds;round++){\n    for",
        ),
        (
            "session.advanceTo(fireAt+collapseRound*6);fireDone=true;return result();",
            """session.advanceTo(fireAt+round*6);
      const status=evacuated();
      if(!status.unresolved.length&&!status.delayed.length){
        relief={...status,at:clock(),state:'clear'};
        fireDone=true;
        return result();
      }
    }
    const status=evacuated();
    relief={...status,at:clock(),state:'observation-stop'};
    if(status.unresolved.length)missing('Survivors still need rescue at observation stop','rescues');
    missing('Rescue or responder withdrawal still in progress');
    return result();""",
        ),
        (
            "  function runFire(",
            """  const evacuated=()=>evacuation(victims.map(id=>npc.get(id)),
    [...pcIds,...[...npc.keys()].filter(id=>id.startsWith('rescuer-'))],at);
  function runFire(""",
        ),
        (
            "Actual post-collapse bucket work at accessible debris and houses under project water/geometry conditions.",
            "Volunteers carry actual pails to named hall fires and houses. Work before withdrawal is retained.",
        ),
        (
            "const activeAssumptions=day?{...assumptions,",
            """const activeAssumptions=day?{...assumptions,
    fire:'Use real rescue and withdrawal. The observation bound is not a roof collapse. Open hall; water targets separate. Refusal uses the chapter outcome.',""",
        ),
    )
    splice(
        "    if(event==='collapse')",
        "    return {ok:true,effects:[observed(ctx.attempt.actor",
        """    if(event==='abandon'){
      check(!helped&&fireStarted&&!fireDone&&clock()===fireAt,'invalid nonintervention');
      return {ok:true,apply:true,payload:{event},effects:[...victims.map(id=>observed(id,'vitality','dead')),
        observed('tavern','fire','doused')],information:[{sourceRef:ref('ashes'),outcome:'no aid'}]};
    }
""",
    )
    splice(
        "    collapsed=true;if(!helped)",
        "  day=extension?.bind(",
        """    check(payload.event==='abandon','unexpected end of fire');
    for(const id of victims){const n=npc.get(id);n.dead=true;n.hp=0;n.rev++;}
    for(const patch of flames.all())flames.douse(patch.id);
    fireOut=true;
  }});
""",
    )
    splice(
        "  const bucket=action(",
        "  // Knock's source",
        """  const bucket=action('bucket',ref('fire'),o=>{
    if(!channelFree(o.actorId,'main'))return [];
    return (held.get(o.actorId)??[]).filter(k=>physical[k]?.name==='Bucket').flatMap(item=>{
      if(at(o.actorId)==='sea'&&physical[item].water===0)return [{item,method:'fill'}];
      if(at(o.actorId)!=='fire-safe'||physical[item].water!==0.5||fireDone)return [];
      return o.visible.coveDay.waterWork.filter(p=>p.remaining>0).map(p=>({item,method:'throw',target:p.id}));
    });
  },ctx=>{
    const {method,item,target}=ctx.attempt;
    return {ok:true,apply:true,effects:[observed(item,'bucket',method==='fill'?'filled':'thrown')],
      information:[{sourceRef:ref('Bucket'),cubicFeet:0.5,fire:target??null}]};
  },ctx=>{
    const {method,item,target}=ctx.attempt;
    if(method==='throw')day.pour(target,physical[item].water);
    physical[item].water=method==='fill'?0.5:0;
    invRevision++;
  });
""",
    )
    change(
        "storm_fire",
        (
            "return Object.freeze({canCast,",
            """return Object.freeze({douse(id){
      const p=patches.find(x=>x.id===id);
      need(p&&!p.out,'no remaining fire');
      p.out=true;revision++;
      return patches.every(x=>x.out);
    },canCast,""",
        ),
    )
    change(
        "storm_cove",
        ("Math.max(0,1-t.delivered)", "Math.max(0,h.loadsPerFire/2-t.delivered)"),
        (
            "const inaccessible=()=>",
            """function pour(target,amount){
      const t=targets.get(target);
      check(t&&amount===0.5&&remaining(t)>=amount,'no payable bucket load');
      t.delivered+=amount;
      if(debris.includes(target)&&!remaining(t))h.putOut(target);
    }
    const inaccessible=()=>""",
        ),
        ("targets.get(p.target).delivered+=p.volume;", "pour(p.target,p.volume);"),
        ("adapters:[shop.sale", "pour,adapters:[shop.sale"),
        (
            "waterWork:fireState().fireDone&&shore.includes(at(id))?",
            "waterWork:shore.includes(at(id))?",
        ),
        (
            ".map(t=>({id:t.id,remaining:remaining(t)}))",
            ".map(t=>({id:t.id,remaining:remaining(t),delivered:t.delivered}))",
        ),
    )
    change(
        "storm_cove_policy",
        (
            "import {scoutByEye}",
            "import {firePlan as response} from './respite_watch.mjs';\nimport {scoutByEye}",
        ),
        ("rest=true,rain=true,", "rest=true,rain='save',"),
        (
            "s.runFire({policy:fireResponse(firePlan,rescuePolicy,rain),...fire});",
            "s.runFire({policy:response(rain,firePlan,rescuePolicy),...fire});",
        ),
    )
    change(
        "storm",
        (
            "if(!channelFree(o.actorId,'main'))return [];\n    return (held.get(o.actorId)",
            "if(!waterActive||!channelFree(o.actorId,'main'))return [];\n    return (held.get(o.actorId)",
        ),
    )
    # Keep the journey helper, remove the different pilot-only selection
    # and the instruction to stop even if a road home is still open.
    snap = files["storm_cove_policy.mjs"].decode()
    before = snap.index("  // Pre-agreed jobs")
    at = snap.index("  function scoutTrip()", before)
    a = snap.index("  if(takeSecond){", at)
    b = snap.index("  if(carrier!==scout)", a)
    change(
        "storm_cove_policy",
        ("import {firePlan as response}", "import {firePlan as response,retrieve}"),
        ("intent='same'", "intent='save-book'"),
        ("caster='wizard'", "caster='available'"),
        ("assign,intents,rendezvous,fireResponse", "intents,rendezvous"),
        (snap[before:at], ""),
        (
            "  s.workAftermath();\n  if(!travel('square'))return end();",
            """  s.workAftermath();
  if(s.result().relief?.state!=='clear')return end();
  for(const id of ids)if(at(id)==='sea'&&!move(id,'fire-safe'))return end();
  if(!travel('square'))return end();""",
        ),
        (
            snap[a:b],
            """  if(takeSecond){
    takeSecond=retrieve(s,{at,action,when,turn,path,owns,pending,scout,intent,caster});
    if(!pending()||!ids.every(id=>at(id)==='cove'))return end();
  }
""",
        ),
    )
    files["respite_watch.mjs"] = (HERE / "respite_watch.mjs").read_bytes()
    binding = json.loads(files["storm.json"])
    binding["card"] = dict(path=SOURCE, sha256=sha(CARD.read_bytes()))
    files["storm.json"] = encode(binding)


def build(work, base=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "external output directory required")
    base_path = parent.build(work, base)
    sources = verify_bundle(base_path, PARENT)
    files = {n: (base_path / n).read_bytes() for n in sources}
    configure(files)
    manifest = encode({n: sha(v) for n, v in files.items()})
    dest = work / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            out = Path(tmp) / "bundle"
            for name, v in files.items():
                write(out / name, v)
            write(out / "manifest.json", manifest)
            out.rename(dest)
    verify_bundle(base_path, PARENT)
    verify_bundle(dest, dest.name)
    return dest
