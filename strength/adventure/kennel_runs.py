"""Replay the original approaches. The policy can react only to events it witnessed."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import advance_report as report
from . import advance_runs as before
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
p = before.p
PLANS = (
    "ordinary",
    "keeperA",
    "keeperB",
    "bond",
    "stand",
    "fire",
    "literal",
    "wait",
    "placate",
    "retreat",
    "lit",
    "boarding",
    "handler",
    "guarded",
    "immediate",
    "loose",
)


def previous(plan):
    return {"lit": "habit", "boarding": "steps"}.get(plan, "ordinary")


def groups():
    return product(PLANS, before.earlier.early.LOCATIONS, p.I.SIDES)


def build(path, target):
    files = opened(path)
    change = p.I.trial.ed.change
    scene = "adventure/ambush_turns.mjs"
    files[scene] = b"import * as kennel from './kennel_rules.mjs';\n" + files[scene]
    files["adventure/kennel_rules.mjs"] = (HERE / "kennel_rules.mjs").read_bytes()
    change(
        files,
        "adventure/picket_board.mjs",
        [
            ("goal,costly=true,allowed", "goal,costly=true,phase=0,allowed"),
            ("point:start,feet:0,diag:0", "point:start,feet:0,diag:phase"),
        ],
    )
    kit = "".join((HERE / f"kennel_{name}.js.inc").read_text() for name in ("watch", "bite"))
    change(
        files,
        scene,
        [
            (
                "  function watch(which,zone,now,positions){",
                """  const wolves=[[15,11],[15,9],[16,10]].map((p,i)=>make('Wolf','hound-'+(i+1),'threshold',[...p,0]));
  function watch(which,zone,now,positions){""",
            ),
            (
                "actors:[...sentries.map(r=>r.actor),...all.map",
                "actors:[...wolves.map(r=>r.actor),...sentries.map(r=>r.actor),...all.map",
            ),
            (
                "    const foes=sentries.map(s=>s.e);",
                "    const orderSeats=[...sentries,...wolves];\n    const foes=orderSeats.map(s=>s.e);",
            ),
            ("const tag=i=>i<4?ids[i]:sentries[i-16].id;", "const tag=i=>i<4?ids[i]:orderSeats[i-16].id;"),
            (
                "const living=()=>sentries.filter(q=>q.e.hp>0);",
                "const living=()=>sentries.filter(q=>q.e.hp>0).concat(activeWolves());",
            ),
            ("const limit=style==='long'?20:style==='brief'?8:12;", "const limit=20;"),
            ("    function endNow(reason){", kit + "    function endNow(reason){"),
            ("      if(!r&&why!=='withdraw'){", "      if(!r&&!['withdraw','break-line'].includes(why)){"),
            (
                "const speed=r.e.m.speed-(r.speedUntil==null?0:10);\n      const boss",
                """const normal=r.e.m.speed-(r.speedUntil==null?0:10);
      let speed=normal;
      if(r.onGround){speed-=normal/2;r.onGround=false;log('get-up',{id:r.id,paid:normal/2});}
      const boss""",
            ),
            ("if(!boss&&note.chiefAt!==null){", "if(!boss&&note.chiefAt!==null&&chained().length){"),
            ("route(here(),2*speed,p=>board.inside", "route(here(),speed+normal,p=>board.inside"),
            ("travel(r.id,plan,speed*(dash?2:1),'run'", "travel(r.id,plan,speed+(dash?normal:0),'run'"),
            (
                "            endNow('first-wolf');",
                "            observedOpening(r);looseWolf(chained()[0],'hand');",
            ),
            (
                "      if(!missile&&i!==1&&r===sentries[2]&&r.reaction){",
                "      if(r.name==='Wolf')resist(id,r.id);\n      if(!missile&&i!==1&&r===sentries[2]&&r.reaction){",
            ),
            (
                "r.e.m.ac-(r!==sentries[2]&&style!=='shield'?2:0)",
                "r.e.m.ac-(r.name==='Goblin'&&style!=='shield'?2:0)",
            ),
            (
                "edge=(r.guarded||(!martial||!melee)&&threat(spot(id)))?-1:0;",
                """const bad=r.guarded||(!martial||!melee)&&threat(spot(id))||r.onGround&&!melee;
          edge=Number(!!r.onGround&&melee)-Number(!!bad);""",
            ),
            (
                "const face=Math.min(...faces),mod=martial?",
                "const face=edge>0?Math.max(...faces):Math.min(...faces),mod=martial?",
            ),
            (
                "extra=i===3&&!edge&&up().some(k=>k!==id&&dist(spot(k),pos(r))<=5);",
                "extra=i===3&&(edge>0||!edge&&up().some(k=>k!==id&&dist(spot(k),pos(r))<=5));",
            ),
            (
                "        if(hit){markHit(r,amount);tempers.add(id);}",
                """        if(hit){markHit(r,amount);tempers.add(id);}
        if(chase&&r.name==='Goblin')provoke(r,!r.e.hp);""",
            ),
            (
                "      if(triage(i,rd))return true;",
                "      news(id);\n      if(triage(i,rd))return true;\n      if(intercept(i,rd,movement))return true;",
            ),
            (
                "      if(!counter(i,enemy,rd))dodge(i);",
                "      if(!counter(i,enemy,rd))dodge(i);else leaveAfterShot(id,movement);",
            ),
            (
                "const hasTrail=lostSighting(id);",
                "const hasTrail=lostSighting(id)&&!(pack.provoked&&hiss.has(id));",
            ),
            (
                "const guards=living().filter(r=>r.id!==exclude).map(pos);",
                "const guards=[...sentries.filter(t=>t.e.hp>0),...teeth()].filter(r=>r.id!==exclude).map(pos);",
            ),
            (
                "const walls=player?guards:up().map(spot);",
                "const walls=player?guards:[...up().map(spot),...(rule.attackVisitors?teeth().map(pos):[])];",
            ),
            (
                "      if(!rd||note.stop)return;",
                """      if(!rd||note.stop)return;
      if(pack.alarm)return; // keep the scheduled investigation even after the last bite
      if(pack.provoked&&!pack.quell&&chained().length&&up().some(id=>witness(spot(id))))return;""",
            ),
            (
                "      if(recall&&squad().every(id=>able(hero(id))&&board.rally(spot(id))))",
                "      if(recall&&!activeWolves().length&&squad().every(id=>able(hero(id))&&board.rally(spot(id))))",
            ),
            (
                "      if(rd>1||style==='straight')return enemyStep(sentries[foes.indexOf(e)],rd);",
                """      const h=foes.indexOf(e);
      if(h>=3){
        if(h===3)tug();
        lunge(wolves[h-3],rd);
        return true;
      }
      if(rd>1||style==='straight')return enemyStep(sentries[h],rd);""",
            ),
            (
                "    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:b=>Math.floor(6*b.ordinal/b.count),\n          canSeeAttacker:()=>true,certify:()=>true},",
                "    return {arena:{sourceRef:REF,testRefs:TEST,turnOffset:kennel.turnClock(),\n          canSeeAttacker:()=>true,certify:()=>true},",
            ),
            (
                "        const member=kind==='pc',who=member?ids[i]:guards[i].id;",
                """        if(kind==='enemy'&&i>=3){
          pack.initiative??=dice(20,'H3','initiative');
          return pack.initiative;
        }
        const member=kind==='pc',who=member?ids[i]:guards[i].id;""",
            ),
            (
                "          observedPost.actors.push(who);",
                """          pack.turns.push([boundary.round,boundary.ordinal,who,t]);
          if(boundary.index<19)observedPost.actors.push(who);
          arrive(boundary);""",
            ),
            (
                "          for(const r of sentries)if(r.speedUntil===boundary.index)",
                "          for(const r of orderSeats)if(r.speedUntil===boundary.index)",
            ),
            (
                "        note.end=orders();",
                """        note.end=orders();
        pack.end=wolves.map(t=>({id:t.id,hp:t.e.hp,point:pos(t),free:!!t.freed}));""",
            ),
        ],
    )
    return seal(target, files).name


def programmes(old, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {k: build(old / "programs" / v, dest) for k, v in load(old, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed program")
    return codes


def queries(rows, plan):
    return [dict(x["q"], kennel=plan) for x in rows if x["contact"]["operation"]["runner"]]


def inputs(home, proof, plan, case, side):
    base = previous(plan)
    name = f"{base}-{case}-{side}"
    rows = load(home, name)
    require(
        proof["cells"][name] == [len(rows), digest(rows)]
        and [x["q"] for x in rows] == before.queries(base, case, side),
        "old approach changed",
    )
    return rows


def run(home, out, n, arms):
    require(1 <= n <= 16 and set(arms) <= set(PLANS), "physical")
    proof = report.public()
    codes = programmes(home, out)
    for plan, case, side in groups():
        if arms and plan not in arms:
            continue
        qs = queries(inputs(home, proof, plan, case, side), plan)
        key = f"{plan}-{case}-{side}"
        if not (out / (key + ".gz")).exists():
            data = p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n) if qs else []
            record(out, key, data)
        rows = load(out, key)
        require([r["q"] for r in rows] == qs, "mixed roster")
        print(
            key,
            len(rows),
            sum(t["contact"]["operation"]["pack"]["released"] > 0 for t in rows),
            digest(rows),
            flush=True,
        )
    for v in codes.values():
        verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
