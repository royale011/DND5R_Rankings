"""Observe one dated executable; compare event addresses without changing the objective."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import stone_days, well_repeat
from . import well_follow as follow
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
CHAPTER = "adventure/ambush.mjs"
ROOM = "adventure/ambush_turns.mjs"
COMBAT = "runtime/standard/tier-adventure-days/trial/combat.mjs"
HARNESS = "adventure/well_practice.mjs"
MODES = ("observe", "event", "fixedInit")


def build(work, parent):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external only")
    work.mkdir(exist_ok=True)
    files = opened(parent)
    files["adventure/well_dice.mjs"] = (HERE / "well_dice.mjs").read_bytes()
    files[HARNESS] = (HERE / "crag_trial.mjs").read_bytes()
    install(
        files,
        HARNESS,
        [
            (
                "const [folder,requests]=process.argv.slice(2);",
                """import {begin,receipt} from './well_dice.mjs';
const [folder,mode,requests]=process.argv.slice(2);""",
            ),
            ("  const {seed,level,post}=q;", "  const {seed,level,post}=q;begin(seed,mode);"),
            ("  return {q,start,first,reply", "  return {addressed:receipt(),q,start,first,reply"),
        ],
    )
    for file in (ROOM, CHAPTER, "adventure/native_payments.mjs"):
        files[file] = b"import {register,labelled} from './well_dice.mjs';\n" + files[file]
    install(
        files,
        "adventure/native_payments.mjs",
        [("a.rest(r.kind==='long',dice);", "a.rest(r.kind==='long',labelled(dice,'rest',0,id,r.kind));")],
    )
    install(
        files,
        COMBAT,
        [("a.deathSave(day.rd[index]);", "a.deathSave(o.deathRoll?o.deathRoll(index,r):day.rd[index]);")],
    )
    install(
        files,
        CHAPTER,
        [
            (
                "h.day.rd[ids.indexOf(ctx.actorId)].die(sides)",
                "labelled(h.day.rd[ids.indexOf(ctx.actorId)],at(ctx.actorId),0,ctx.actorId,name,ctx.attempt.target).die(sides)",
            ),
            (
                "const face=h.day.rd[ids.indexOf(ctx.actorId)].die(20)",
                "const face=labelled(h.day.rd[ids.indexOf(ctx.actorId)],at(ctx.actorId),0,ctx.actorId,'first-aid',target).die(20)",
            ),
            (
                "const face=kit?null:h.day.rd[ids.indexOf(ctx.actorId)].die(20)",
                "const face=kit?null:labelled(h.day.rd[ids.indexOf(ctx.actorId)],at(ctx.actorId),0,ctx.actorId,'stabilize','guide').die(20)",
            ),
        ],
    )
    install(
        files,
        ROOM,
        [
            (
                "  const guide={...fullHealth(1)",
                """  register(day,ids);
  const deathRoll=(i,n)=>labelled(day.rd[i],current,n,ids[i],'death');
  const guide={...fullHealth(1)""",
            ),
            (
                "dispatch:{sceneInitiative:true,onTurn:hero",
                "dispatch:{deathRoll,sceneInitiative:true,onTurn:hero",
            ),
            (
                "dispatch:{sceneInitiative:true,surprised:()=>which==='road',onTurn:pcTurn",
                """dispatch:{deathRoll,sceneInitiative:true,surprised:()=>which==='road',
      denInit:(kind,i)=>{
        const who=kind==='pc'?ids[i]:rs[i]?.id??'guide';
        const d=labelled(kind==='pc'?day.rd[i]:day.r,which,0,who,'initiative');
        const first=d.die(20);
        return kind==='pc'&&which==='road'?Math.min(first,d.die(20)):first;
      },onTurn:pcTurn""",
            ),
            ("const hours=day.r.die(4)", "const hours=labelled(day.r,current??'start',0,id,'wake').die(4)"),
            (
                "Actor.prototype.deathSave.call(a,i<0?day.r:day.rd[i])",
                "Actor.prototype.deathSave.call(a,labelled(i<0?day.r:day.rd[i],current,0,id,'post-death'))",
            ),
            (
                "Actor.prototype.deathSave.call(guide,day.r)",
                "Actor.prototype.deathSave.call(guide,labelled(day.r,current,round,'guide','death'))",
            ),
            (
                "const first=day.r.die(20),second=edge?day.r.die(20):first",
                """const step=labelled(day.r,current,round,r.id,melee?'blade':'spear',ids[i],j);
      const first=step.die(20),second=edge?step.die(20):first""",
            ),
            (
                "hit?day.r.sum(critical?2:1,6)",
                "hit?labelled(day.r,current,round,r.id,'damage',ids[i],j).sum(critical?2:1,6)",
            ),
            (
                "const amount=day.r.die(6),before=health(guide)",
                "const amount=labelled(day.r,current,round,r.id,'throw','guide').die(6),before=health(guide)",
            ),
            (
                "    const a=day.party[i],p=a.p,d=day.rd[i];if(!able(a))return true;",
                """    const a=day.party[i],p=a.p;if(!able(a))return true;
    const castRoll=(what,who)=>labelled(day.rd[i],current,frame.boundary.round,ids[i],what,who);""",
            ),
            ("points=d.sum(rank*2,4)", "points=castRoll('Healing Word',patient.id).sum(rank*2,4)"),
            (
                "face=d.die(20);passed=face+modifier",
                "face=castRoll('Medicine','guide').die(20);passed=face+modifier",
            ),
            (
                "const adv=melee?0:edge,h=attackRoll(d,",
                "const adv=melee?0:edge,h=attackRoll(castRoll(name,t.id),",
            ),
            (
                "d.sum(h,melee?8:6)+p.stat[1]+(sneak?d.sum(h,6)",
                "castRoll(name+'-harm',t.id).sum(h,melee?8:6)+p.stat[1]+(sneak?castRoll('sneak',t.id).sum(h,6)",
            ),
            (
                "const face=i===1?day.r.die(20):null,h=i===1?Number(face+t.e.m.save[1]<p.dc):attackRoll(d,",
                "const face=i===1?labelled(day.r,current,frame.boundary.round,ids[i],name,t.id).die(20):null,h=i===1?Number(face+t.e.m.save[1]<p.dc):attackRoll(castRoll(name,t.id),",
            ),
            ("damage(t,d.sum(h,i===2?10:8))", "damage(t,castRoll(name+'-harm',t.id).sum(h,i===2?10:8))"),
        ],
    )
    if b"function referenceWeapon(" in files[ROOM]:
        install(
            files,
            ROOM,
            [
                (
                    "const roll=attackRoll(d,p.stat[1]+p.pb",
                    "const roll=attackRoll(castRoll('Ref '+label,t.id),p.stat[1]+p.pb",
                ),
                (
                    "damage(t,d.sum(roll,melee?4:6)",
                    "damage(t,castRoll('Ref '+label+'-harm',t.id).sum(roll,melee?4:6)",
                ),
            ],
        )
    else:
        install(files, ROOM, [("()=>d.die(4)+1", "()=>castRoll('Magic Missile',t.id).die(4)+1")])
    return seal(work, files)


def run(home, out, n, modes, limit=None, repeat=False):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(modes) <= set(MODES),
        "check test",
    )
    out.mkdir(exist_ok=True)
    roots = load(home, "links")
    copies = {k: build(out / "programs", home / "programs" / roots[k]) for k in ("main", "1", "2")}
    programs = {k: v.name for k, v in copies.items()}
    if not (out / "links.gz").exists():
        record(out, "links", programs)
    require(load(out, "links") == programs, "changed trial")
    for mode in modes or MODES:
        for side in ("full", "ref"):
            qs = well_repeat.cases("exit", side) if repeat else follow.questions("exit", side)
            if limit:
                qs = qs[:limit]
            replies = {}
            for level in (0,) if side == "full" else (1, 2):
                p = copies[str(level or "main")]
                jobs = [q for q in qs if not level or q["level"] == level]
                output = stone_days.jobs([*stone_days.NODE, str(p / HARNESS), str(p), mode], jobs, n, 3)
                verify_bundle(p, p.name)
                for r in output:
                    x = json.loads(gzip.decompress(base64.b64decode(r, validate=True)))
                    q = x["q"]
                    replies[q["level"], q["seed"], q["grid"]] = x
            batch = [replies[q["level"], q["seed"], q["grid"]] for q in qs]
            require([v["q"] for v in batch] == qs, "orders")
            record(out, side + "-" + mode, batch)
            print(mode, side, len(batch), sum(r["delivered"] for r in batch), digest(batch), flush=True)


if __name__ == "__main__":
    repeat = "--repeat" in sys.argv
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        [v for v in sys.argv[4:] if v != "--repeat"],
        repeat=repeat,
    )
