"""Kas, chapter 10. A predeclared carrier, actual main action, shared single charge."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import continuity_edition as build
from . import continuity_late as previous
from . import continuity_trials as origin
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .live_pilot import sha
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
NPC = "adventure/reseal_encounter.mjs"
SCENE = "adventure/reseal.mjs"
TACTIC = "adventure/reseal_policy.mjs"
DRIVER = "adventure/continuity_later.mjs"
CARRIERS = ("Rogue", "Cleric", "Wizard")
MODES = ("current", "wounds")
PLANS = ("save", "signal", "break", "hold")


def issued(root, source, owner):
    require(owner in CARRIERS, "hands")
    files = opened(source)
    install(
        files,
        build.OUTLOOK,
        [
            (
                "  // litTorch",
                """  items.push({id:'loan',holder:'"""
                + owner
                + """',held:false,kind:'plain',
      uid:'Chime of Exile|VEoR',sourceRef:'5etools-src/data/items.json#/item/444'});
  // litTorch""",
            )
        ],
    )
    install(
        files,
        "adventure/continuity_driver.mjs",
        [
            (
                "const trace={q,spec,",
                """const loan=h.inventory.inspect('loan');
  assert.equal(loan.holder,'"""
                + owner
                + """');
  assert.equal(loan.uid,'Chime of Exile|VEoR');
  assert.equal(loan.held,false);
  const trace={loan:{owner:loan.holder,received:true,remaining:1,seenAtRidge:reached,
    condition:'issued-at-sanctum'},q,spec,""",
            )
        ],
    )
    return seal(root, files)


def edition(root, base, mercy):
    p = previous.edition(root, base)
    files = opened(previous.spare(root, p) if mercy else p)
    install(
        files,
        "adventure/party_source.mjs",
        [
            ("currentTurn=null}){", "currentTurn=null,extendPayment=null}){"),
            (
                "const publicIO=Object.freeze({snapshot:io.snapshot,enumerate:io.enumerate,commit:io.commit,plan:io.plan});",
                """const payment=extendPayment?.({id,actor,io}) ?? io;
    const publicIO=Object.freeze({snapshot:payment.snapshot,enumerate:payment.enumerate,commit:payment.commit,plan:io.plan});""",
            ),
        ],
    )
    rules = json.loads(files["adventure/reseal-rules.json"])
    pack = json.loads(files["packet.json"])
    for k, file, pointer in (
        ("chime", "items.json", "/item/444"),
        ("Command", "spells/spells-xphb.json", "/spell/56"),
        ("Disintegrate", "spells/spells-xphb.json", "/spell/101"),
    ):
        row = read(file, pointer)
        ref = {
            "path": "5etools-src/data/" + file,
            "pointer": pointer,
            "name": row["name"],
            "sourceId": row["source"] + ":5etools-src/data/" + file + "#" + pointer,
            "sha256": sha((ROOT / "5etools-src/data" / file).read_bytes()),
            "visibility": "public",
        }
        rules[k] = {"row": row, "ref": ref}
        if not any(v["sourceId"] == ref["sourceId"] for v in pack["sources"]):
            pack["sources"].append(ref)
    files["adventure/reseal-rules.json"] = encode(rules)
    files["packet.json"] = json.dumps(pack, separators=(",", ":"), ensure_ascii=False).encode()
    install(
        files,
        SCENE,
        [
            (
                "export function openReseal(",
                "import {digest} from './live_actor.mjs';\nexport function openReseal(",
            ),
            (
                "  const inventory=createCastingInventory(",
                (HERE / "chime_custody.js.inc").read_text() + "  const inventory=createCastingInventory(",
            ),
            (
                "items:[...ids.flatMap",
                "items:[{id:'chime',holder:owner,held:true,kind:'plain',uid:'Chime of Exile|VEoR',sourceRef:ref('chime')},...ids.flatMap",
            ),
            ("party=openParty({clock,dice,members:", "party=openParty({clock,dice,extendPayment,members:"),
            ("if(before>0&&a.hp===0){", "if(before>0&&a.hp===0){if(id===owner)dropped=true;"),
            (
                "    reading,accept,refuse,need,note,weapon,canSee,",
                """    reading,accept,refuse,need,note,weapon,canSee,
    heldChime,readUses:()=>uses,guard:prior.response,
    revealLink(ctx,listeners){
      for(const id of listeners)observe(id,ctx.actionId,[{subject:'Kas',predicate:'ritual-location',value:cave,sense:'sight'}]);
      note('link-revealed',{listeners,sourceRef:ref('secret')});
    },""",
            ),
            (
                "return Object.freeze({party,changes,",
                "return Object.freeze({party,available:()=>uses,changes,",
            ),
        ],
    )
    hook = (HERE / "chime_kas.js.inc").read_text()
    if not mercy:
        hook = hook.replace("&&!unconscious", "")
    install(
        files,
        NPC,
        [
            (
                "({rules, ids, clock, dice, member,",
                "({heldChime,readUses,revealLink,guard,rules, ids, clock, dice, member,",
            ),
            ("  const holdsRapier=id=>", hook + "  const holdsRapier=id=>"),
            (
                "    view:id=>({target:visible(id)",
                "    view:id=>({called:capacity-remaining,canRing:heldChime(id),target:visible(id)",
            ),
            ("state:()=>({hp,zone,yielded", "state:()=>({hp,zone,yielded,exiled,remaining"),
            (
                "revealLink(ctx,participants().filter(able));",
                "revealLink(ctx,participants().filter(able));zone='Tovag';",
            ),
        ],
    )
    install(
        files,
        TACTIC,
        [
            (
                "function opposeKas(scene,{seconds=180}",
                "function opposeKas(scene,{seconds=180,strategy='save'}",
            ),
            (
                "      if(id==='Fighter'||id==='Rogue'){",
                """      const press=['break','hold'].includes(strategy)&&actor.visible.called<3;
      const rank=id==='Wizard'?[6,7,8,9].find(k=>state.slots[k-1]>0):state.slots[0]?1:null;
      const urgent=actor.visible.allies.some(a=>a.appearance!=='standing');
      if(weak && actor.visible.canRing && (strategy==='signal'||strategy!=='save'&&!press)){
        perform(scene,id,'sound-chime');
      }else if(press&&!weak&&rank&&(id==='Wizard'||id==='Cleric'&&!urgent)){
        perform(scene,id,'pressure-kas',{rank});
      }else if(id==='Fighter'||id==='Rogue'){""",
            ),
        ],
    )
    install(
        files,
        DRIVER,
        [
            ("{mode:q.mode,record:q.record}", "{mode:q.mode,record:q.record,response:q.policy}"),
            ("if(!stop)opposeKas(s);", "if(!stop)opposeKas(s,{strategy:q.policy});"),
            (
                "  const told=r.notes.filter",
                """  const shot=r.notes.filter(x=>x.kind==='sounded');
  const invoices=s.audit().filter(e=>e.type==='payment'&&e.accepted&&e.adapterId==='sound-chime');
  assert.ok(invoices.length===shot.length&&shot.length<=1&&s.available()+shot.length===1);
  assert.equal(!!shot[0]?.pass,!!r.Kas.exiled);
  assert.equal(r.Kas.zone==='Tovag',!!r.Kas.exiled);
  const learned=r.notes.some(x=>x.kind==='link-revealed'&&x.listeners.length);
  const charges=r.notes.filter(x=>x.kind==='contested');
  const told=r.notes.filter""",
            ),
            (
                "  return {" + ("mercy," if mercy else "") + "chances:s.chances(),",
                "  return {"
                + ("mercy," if mercy else "")
                + """owner:q.record.loan.owner,policy:q.policy,uses:s.available(),shot,learned,charges,
    remaining:r.Kas.remaining,disclosed:learned||told.some(x=>x.listeners.length>0),chances:s.chances(),""",
            ),
        ],
    )
    return seal(root, files)


def approach(root, versions, out, n):
    base = build.earlier(root, versions, "square", "same")
    qs = origin.questions("same")[::60]
    require(
        len(qs) == 64 and all(q["second"] == 1 and q["phase"] == 0 and q["dash"] and q["care"] for q in qs),
        "different approach",
    )
    for owner in CARRIERS:
        p = issued(root, base, owner)
        a = jobs([*NODE, str(p / "adventure/continuity_driver.mjs")], qs, n, 4)
        verify_bundle(p, p.name)
        (out / (owner + ".gz")).write_bytes(gzip.compress(encode({"program": p.name, "rows": a}), mtime=0))


def scenarios(out, nonlethal):
    for role in CARRIERS:
        rows = json.loads(gzip.decompress((out / (role + ".gz")).read_bytes()))["rows"]
        for r in rows:
            require(r["loan"]["owner"] == role, "changed holder")
            entry = previous.handoff(r) | {"loan": r["loan"]}
            for mode in MODES:
                for policy in PLANS:
                    yield {
                        "seed": r["q"]["seed"],
                        "key": digest([entry, mode, policy, nonlethal, r["q"]["seed"]]),
                        "mode": mode,
                        "record": entry,
                        "policy": policy,
                    }


def run(root, out, n):
    require(
        1 <= n <= 16
        and not out.exists()
        and all(not x.resolve().is_relative_to(ROOT.resolve()) for x in (root, out)),
        "external runtime only",
    )
    out.mkdir()
    root.mkdir(exist_ok=True)
    versions = build.inputs(root)
    approach(root, versions, out, n)
    for label, mercy in (("direct", False), ("capture", True)):
        p = edition(root, versions["reseal"], mercy)
        qs = list(scenarios(out, mercy))
        for i in range(0, len(qs), 192):
            items = qs[i : i + 192]
            rows = jobs([*NODE, str(p / DRIVER)], items, n, 2)
            require([v["key"] for v in rows] == [x["key"] for x in items], "reordered cases")
            (out / f"{label}-{i}.gz").write_bytes(
                gzip.compress(encode({"program": p.name, "rows": rows}), mtime=0)
            )
            print(label, i, sum(v["learned"] for v in rows), sum(v["disclosed"] for v in rows), flush=True)
        verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
