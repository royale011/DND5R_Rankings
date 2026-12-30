"""Same Session, roster, combat and material inventory as the selected 1E run."""

import json
import tempfile
from pathlib import Path

from . import expedition_edition, gatehouse, gatehouse_adapt
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EVIDENCE = ROOT / "docs/work-notes/adventure-policy-evidence/expedition-20261214"
SOURCES = HERE / "recovery_sources.json"
FILES = ("recovery_muster.mjs", "recovery_after.mjs", "recovery_credit.mjs")
PARENTS = {
    "react": "dd492a8c465871c1233f380551e04d815f93c4ea534986b5f6d2a05fcd66c79d",
    "hurry": "4f8ffc96fe5f70c44efee6110b3a0c2ebc3950d5cbe57bf242b65d4b73bead44",
}


def check_sources():
    db = {}
    raw = json.loads(SOURCES.read_bytes())
    for key, (name, path, pin) in raw.items():
        if name not in db:
            db[name] = json.loads((ROOT / "5etools-src/data" / name).read_bytes())
        q = db[name]
        for s in path.split("/")[1:]:
            q = q[int(s)] if isinstance(q, list) else q[s]
        require(digest(q) == pin, "changed book entry " + key)
    return raw


def cold(root):
    base = expedition_edition.parent.build(root / "original")
    other = expedition_edition.alternative(root)
    for key, expected in PARENTS.items():
        entry = expedition_edition.build(
            root, base, reactive=other if key == "react" else None
        )
        gestures = gatehouse.build(root, entry, entry.name, "signal")
        parent = gatehouse_adapt.build(root, gestures, gestures.name, selective=True)
        require(parent.name == expected, "changed comparison party")
    return root


def patch(files):
    for name in FILES:
        files["adventure/" + name] = (HERE / name).read_bytes()
    pins = check_sources()
    files["adventure/recovery_sources.json"] = encode(pins)
    rules = json.loads(files["adventure/trail_rules.json"])
    for key, (n, p, h) in pins.items():
        rules.setdefault(key, {"ref": "5etools-src/data/" + n + "#" + p, "sha256": h})
    files["adventure/trail_rules.json"] = encode(rules)
    install(
        files,
        "adventure/mountain.mjs",
        [
            ("openMountain({trail={},", "openMountain({policy='prior',trail={},"),
            ("seed,mountain:{edition,", "seed,mountain:{policy,edition,"),
        ],
    )
    install(
        files,
        "adventure/stone_tooth.mjs",
        [
            (
                "import { createHash }",
                "import {aftercare} from './recovery_after.mjs';\nimport { createHash }",
            ),
            (
                "  const incident=contactClock(env);",
                """  const incident=contactClock(env);
  const after=aftercare({env,io,field,incident,zones,edges});""",
            ),
            (
                "    started: () => active,",
                "    after, started: () => active||after.started(),",
            ),
        ],
    )
    install(
        files,
        "adventure/expedition_pack.mjs",
        [
            (
                "  return { open, collect, signOff,",
                """  function charge(cp){
    assert.ok(Number.isSafeInteger(cp)&&cp>0&&cp<=cash);
    cash-=cp;
  }
  return {balance:()=>cash,charge,open, collect, signOff,""",
            )
        ],
    )
    install(
        files,
        "adventure/stone_party.mjs",
        [
            (
                "  function slowFall(target, range, visible) {",
                """  // The caller has observed an empty, lit landing 15 feet beyond
  // the pen. Losing a spellbook does not remove an already prepared spell.
  function blinkFromPen(id,visible){
    const s=session();
    assert.ok(at(id)==='pen6'&&state(id).hp>0);
    if(!visible)return null;
    turn(id);
    const spell='Misty Step',route='slot',m=member(id);
    for(const g of m.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes(route))){
      const claim={spell,route,grantId:g.grantId};
      const [q]=m.io.enumerate({actorId:id,adapterId:'trail-spell',claim},m.io.snapshot());
      if(!q)continue;
      const {rank,duration,channel}=q.cost;
      assert.ok(rank===2&&channel==='bonus');
      const before=state(id);
      const [event]=finish([issue(id,{kind:'spell',offer:{action:spell,target:'cave5'},ref:source(spell),
        effects:ctx=>[{...transfer(ctx,id,'pen6','cave5'),mode:'teleport'}],
        plan:{channel,duration,payment:{timing:'start',claim:{...claim,rank}}}})]);
      assert.ok(event.payment.paid&&state(id).slots[rank-1]===before.slots[rank-1]-1&&at(id)==='cave5');
      return {id,at:event.at,rank,spell,event:event.id,feet:15};
    }
    return null;
  }
  function slowFall(target, range, visible) {""",
            ),
            ("return { at, member, state,", "return {blinkFromPen,at, member, state,"),
        ],
    )
    install(
        files,
        gatehouse.MOUNT,
        [
            (
                "export function mountainRegistry(day,roster,{edition,",
                """import {muster} from './recovery_muster.mjs';
export function mountainRegistry(day,roster,{policy,edition,""",
            ),
            (
                "  const stuck=new Set();",
                """  const stuck=new Set(),reply=muster(policy);
  let idleStart=null,stationary=null,continuing=false,elapsedRounds=0;
  const recovered=new Set();
  function canPause(i){
    if(pc[i]<=20)return true;
    if(policy!=='vigil')return false;
    const last=history.findLast(e=>e.action==='pc-decision'&&e.id===ids[i]);
    return !!last&&last.choice.main==='wait'&&!last.choice.bonus&&last.choice.goal===pc[i]&&!last.view.foes.length;
  }
  function handover(){
    if(policy==='prior'||!day.party.some((a,i)=>!a.dead&&a.stable&&a.hp===0&&pc[i]>20)||
        day.party.some((a,i)=>!a.dead&&(a.hp===0&&!a.stable||able(a)&&!canPause(i)||rescue.hasLoad(i)))){
      idleStart=null;stationary=null;return false;
    }
    const key=JSON.stringify([pc,door,ropes,rows.map(r=>[r.point,r.zone,r.e.hp,r.progress,r.ammo]),
      day.party.map(a=>[a.hp,a.dead,a.stable,a.slots])]);
    if(key!==stationary){idleStart=clock();stationary=key;}
    return clock()-idleStart>=18;
  }""",
            ),
            (
                ",choice=chooseMountainAction(v);record({action:'pc-decision'",
                """,initial=chooseMountainAction(v);
    const choice=continuing&&recovered.has(ids[i])?
        chooseMountainAction(freeze({...v,phase:'retreat',order:{...v.order,goal:'withdraw'}})):
        reply(v,initial,detail=>record({...detail,sourceRef:REF}));
    record({action:'pc-decision'""",
            ),
            (
                "    rows,door,ropes,history,",
                """    rows,door,ropes,history,
    observers(id){const i=ids.indexOf(id);need(i!==-1,'unknown contact');
      return rows.filter(r=>npcSees(r,i)&&!bridge.state(r)).map(r=>r.id);},
    service(){return {idleStart,held:ids.filter((_,i)=>rescue.hasLoad(i)),next:Object.fromEntries(recoveries)};},""",
            ),
            (
                "      need(!started&&id==='front-door'&&z==='outside'&&sourceStatus(),'unbound/unverified Mountain Door entry');started=true;",
                """      if(id==='wake-return'){
        need(started&&stopReason==='await-recovery'&&policy!=='prior'&&recovered.size>0&&sourceStatus(),'unearned resumption');
        continuing=true;elapsedRounds=lastRound;idleStart=null;stationary=null;stopReason=null;
      }else {need(!started&&id==='front-door'&&z==='outside'&&sourceStatus(),'unbound/unverified Mountain Door entry');started=true;}""",
            ),
            (
                "need(ids.every(id=>positions.find(p=>p.id===id)?.at==='outside')",
                "need(ids.every((id,i)=>positions.find(p=>p.id===id)?.at===(continuing?zone(pc[i]):'outside'))",
            ),
            (
                "          if(gaps.size){stopReason=",
                "          if(handover()&&!gaps.size){stopReason='await-recovery';return true;}\n          if(gaps.size){stopReason=",
            ),
            (
                "    const r=byEnemy.get(e);need(r&&frame.boundary",
                "    round+=elapsedRounds;const r=byEnemy.get(e);need(r&&frame.boundary",
            ),
            (
                "lastRound=Math.max(lastRound,boundary.round);",
                "lastRound=Math.max(lastRound,boundary.round+elapsedRounds);",
            ),
            (
                "const before=health(a);healAmount(a,1);",
                "const before=health(a);healAmount(a,1);recovered.add(id);",
            ),
        ],
    )


def build(work, base, expected):
    require(
        expected in PARENTS.values() and base.name == expected,
        "unrecognized expedition",
    )
    require(not work.resolve().is_relative_to(ROOT), "external work required")
    work.mkdir(parents=True, exist_ok=True)
    files = {n: (base / n).read_bytes() for n in verify_bundle(base, expected)}
    patch(files)
    manifest = encode({n: sha(b) for n, b in files.items()})
    dest = work / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for k, v in files.items():
                write(Path(tmp) / "run" / k, v)
            write(Path(tmp) / "run/manifest.json", manifest)
            (Path(tmp) / "run").rename(dest)
    verify_bundle(dest, dest.name)
    return dest
