"""Pre-entry F1 route under independently specified timing and slot policies."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import grid_policy as grid
from . import receipt_trials as receipt
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

PANELS = (68113501, 69319801)
OPTIONS = ("threshold", "arrival", "room")
PLANS = ("available", "save")
native = receipt.native


def schedule(pilot=False):
    for start in (PANELS if pilot else (68492701, 69204101)):
        for i, mode, ref, alarm, plan, sprint in product(
            range(2 if pilot else 32),
            grid.MODES,
            (False, True),
            OPTIONS,
            PLANS,
            (False, True),
        ):
            req = receipt.parent.trial.instructions("guard", "regular")
            req.update(
                recovery="none",
                acceptReturn=True,
                conserve=False,
                activation=alarm,
                sprint=sprint,
                reserve=plan == "save",
            )
            for approach in (
                ("group", "first", "around")
                if sprint and plan == "save" and alarm == "threshold"
                else (
                    ("group", "around")
                    if plan == "save" and alarm == "threshold"
                    else ("group",)
                )
            ):
                yield {
                    "day": "4A",
                    "seed": start + i,
                    "mode": mode,
                    "control": ref,
                    "request": {
                        **req,
                        "aim": "first" if approach == "first" else "group",
                        "passAllies": approach != "around",
                    },
                    "activation": alarm,
                    "plan": plan,
                    "sprint": sprint,
                    "approach": approach,
                }


def key(q):
    return q["mode"], q["control"]


def scripts():
    files = receipt.parent.scripts()
    files["aftermath_crown_probe.mjs"] = (HERE / "corridor_play.mjs").read_bytes()
    return files


def child(parent):
    body = native.files(parent)
    native.add(body, "corridor_target.mjs")
    name = "adventure/icecrown_finish_policy.mjs"
    body[name] = b"import {safeCentre} from './corridor_target.mjs';\n" + body[name]
    install(
        body,
        name,
        [
            (
                "const center=space.copy(target);",
                """const center=inHall&&api.arrangement.options.aim==='group'?
        safeCentre(space,id,foeIds().filter(f=>visible(id,f,120)),ids,zoneSphere,space.copy(target)):space.copy(target);""",
            ),
        ],
    )
    install(
        body,
        "adventure/icecrown_geometry.mjs",
        [
            (
                "  const walkAcross=(id,to)=>",
                """  const doorway=(id,p)=>p.y+p.w===1&&free(rect(p.x,1,p.w),real,id);
  const walkAcross=(id,to)=>""",
            ),
            ("p.y!==0||to!==real", "!doorway(id,p)||to!==real"),
            ("through,walkAcross,next", "through,pursue,doorway,walkAcross,next"),
            (
                "  function contact(id,target,pass,left){",
                """  function pursue(id,pass,left){
    const z=zone(id),start=at.get(id);
    return approach({start,goal:p=>doorway(id,p),
      canPass:p=>free(p,z,id,pass),canStop:p=>free(p,z,id),
      price:walk.price,debt:walk.initial(id),left});
  }
  function contact(id,target,pass,left){""",
            ),
        ],
    )
    install(
        body,
        "adventure/icecrown_finish_policy.mjs",
        [
            ("[S]:point(-1,-11)", "[S]:point(0,-11,2)"),
            ("let inF2=!pursuit", "let alarm=false,entered=null,inF2=!pursuit"),
            (
                "!rescue.hold()",
                "(!rescue.hold()&&!(inHall&&api.arrangement.options.reserve))",
            ),
            (
                "const raw=roll(id).sum(5+r,6);",
                """const raw=scoped(day,roll(id),'action',id,'Fireball').sum(5+r,6);
      log('area',{id,spell:'Fireball',targets:foeIds().filter(closeToCenter),center,raw});""",
            ),
            ("day.r.sum(4,6)", "scoped(day,day.r,'action',f,'stench',id).sum(4,6)"),
            ("ranks.slice(0,4)", "ranks.filter(n=>n>=6)"),
            ("...ranks.slice(0,7)", "...ranks.filter(n=>n>=3)"),
            (
                "ctx.spendMain('Dash: pursue');left+=a.p.speed;",
                """ctx.spendMain('Dash: pursue');left+=a.p.speed;
      if(id==='Rogue'&&api.arrangement.options.sprint&&a.bonus&&a.p.cls==='Rogue'&&a.p.level>=2){
        a.bonus=false;left+=a.p.speed;log('cunning-dash',{id,bonusLeft:a.bonus,speed:a.p.speed,left});
      }""",
            ),
            (
                "const surge=(center,targets)=>{",
                """if(z(id)===real&&!entered&&api.arrangement.options.activation==='room')return;
    const surge=(center,targets)=>{""",
            ),
            ("day.r.sum(7,6)", "scoped(day,day.r,'action',id,'Divine Surge').sum(7,6)"),
            (
                "    if(!space.walkAcross(id,real))return false;\n    inF2=true;",
                """    const origin=space.copy(id);
    if(!space.walkAcross(id,real))return false;
    const feet=5*origin.w;
    if(id!==S)entered=id;
    if(id!==S||api.arrangement.options.activation==='threshold')inF2=true;""",
            ),
            (
                "detail:{sourceRef:ref('f1'),feet:5}",
                "detail:{sourceRef:ref('f1'),feet}",
            ),
            (
                "to:real,feet:5,sourceRef",
                "to:real,origin,dest:space.copy(id),feet,sourceRef",
            ),
            (
                "const stepToExit=id=>space.next(id,p=>p.y===0);",
                "const stepToExit=id=>space.next(id,p=>space.doorway(id,p));",
            ),
            (
                "      while(left>=5&&z(id)===F1){",
                """      if(api.arrangement.options.passAllies){
        const pass=ids.filter(p=>p!==id&&z(p)===F1);
        space.walk.rubble(c=>pass.some(p=>unit(p).dead&&space.copy(p).x===c.x&&space.copy(p).y===c.y));
        const steps=space.pursue(id,pass,left);
        for(const p of steps){
          if(!space.move(id,p.x,p.y,left,pass))throw Error('incomplete approach');
          left-=space.walk.spent(id);log('move',{id,to:space.copy(id),left});
        }
        space.walk.rubble(()=>false);
        if(left>=5&&space.doorway(id,space.copy(id))&&across(id))left-=5;
      }else while(left>=5&&z(id)===F1){""",
            ),
            ("if(space.copy(id).y===0){", "if(space.doorway(id,space.copy(id))){"),
            (
                "left-=5;log('move',{id,to:space.copy(id),left});",
                "left-=space.walk.spent(id);log('move',{id,to:space.copy(id),left});",
            ),
            (
                "left-=5;log('move',{id,to:space.copy(id),left,sourceRef",
                "left-=space.walk.spent(id);log('move',{id,to:space.copy(id),left,sourceRef",
            ),
            (
                "function pc(id,ctx){visage();",
                "function pc(id,ctx){if(entered)return;visage();",
            ),
            (
                "const left=moveNpc(id,p=>p.y===0,e.m.speed.fly.number);\n      if(left>=5)across(id);",
                """const prior=space.copy(id);
      const left=moveNpc(id,p=>space.doorway(id,p),e.m.speed.fly.number);
      const crossed=left>=10&&across(id);
      if(!alarm&&(crossed||left<e.m.speed.fly.number)){
        alarm=true;log('alarm',{id,prior,crossed});
      }""",
            ),
            ("hostile(e){if(!failed)", "hostile(e){space.walk.begin(e.id);if(!failed)"),
            ("if(!inF2||failed)return;", "if(!inF2||failed||entered)return;"),
            (
                "  return {attacked:",
                """  return {cut(){
    if(entered)return 'arrival';
    if(failed)return 'corpse';
    if(!able(S)&&!retreat&&aboms.every(id=>!able(id)))return 'no-retreat';
    if(ids.every(id=>!able(id))&&!care.needsDecision())return 'no-actor';
    return null;
  },attacked:""",
            ),
            # In the western arm all five rows are clear. Legal centre points
            # include empty squares. The same area damage applies to every hit.
            (
                "const row=rows[0],vote=",
                """if(z(id)===F1&&near.length>=3&&(!rows.length||rows[0].targets.length<3)){
        const search=[];
        for(let y=-14;y<=-8;y++)for(let x=-23;x<=2;x++){
          const c=point(x,y);
          if(space.dist(c,space.copy(id))>120)continue;
          const targets=near.filter(t=>zoneSphere(c,t,20));
          if(targets.length>=3)search.push({c,targets});
        }
        if(search.length)rows.unshift(search.sort((a,b)=>b.targets.length-a.targets.length)[0]);
      }
      const row=rows[0],vote=""",
            ),
        ],
    )
    install(
        body,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "      for(const a of day.party)a.slotTurn=false;\n      const hasTurn=",
                """      log('door-turn',{id:owner,place:space.copy(owner),hp:unit(owner).hp,alive:ids.filter(able),dragon:dragon.hp});
      for(const a of day.party)a.slotTurn=false;
      const hasTurn=""",
            ),
            (
                "      log('roster',",
                """      const boundaryStop=extra.cut();
      if(boundaryStop)log('terminal',{reason:boundaryStop});
      log('roster',""",
            ),
            (
                "cleared=step%n===0&&(extra ? extra.terminal() : monsters.every(e=>e.hp===0));",
                "cleared=!!boundaryStop;",
            ),
        ],
    )
    return native.seal(parent.parent, body)


def build(root):
    out = {}
    for k, p in receipt.parent.repeat.build(root).items():
        watch = receipt.parent.stages(p, False)
        out[k] = child(receipt.extend(watch))
    return out


def evidence():
    sig = {}
    for prefix in ("src", "cn"):
        p = ROOT / f"5etools-{prefix}/data"
        sig[prefix] = [
            digest(
                json.loads((p / "class/class-rogue.json").read_bytes())["classFeature"][
                    27
                ]
            ),
            digest(json.loads((p / "actions.json").read_bytes())["action"][6]),
        ]
    require(
        sig
        == {
            "src": [
                "9ed9fe97a68894ac4a20182992407380d73a07e3ce4993fbd577431dac729576",
                "321afcc200fc43d7d384dd2ee23279f2219f86f762988cfa129e0732c6696afc",
            ],
            "cn": [
                "aacd199f1357233eab5f7c5c0f31b019be3795c4654270c09942e585b89f340a",
                "e9c9330d50397890859badc0253a2b55562eb961d4d89d03196266988203a469",
            ],
        },
        "changed Cunning Action or Dash",
    )
    return sig


def label(pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "parent": receipt.label(),
        "cunning": evidence(),
        "cases": digest(list(schedule(pilot))),
        "files": {n: sha(b) for n, b in scripts().items()},
        "aim": sha((HERE / "corridor_target.mjs").read_bytes()),
        "trial": sha((HERE / "corridor_trials.py").read_bytes()),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    receipt.parent.earlier.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(a.pilot),
        scripts(),
        build,
        lambda: schedule(a.pilot),
        key,
    )
