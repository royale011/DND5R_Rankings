"""Opt-in child of the sealed 4D party. No free restart at the corner."""

import argparse
import json
from pathlib import Path

from . import grid_policy
from . import outpost_entry as gate
from . import outpost_trials as field
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = field.LAB
SPELLS = {125: "Etherealness", 309: "Silence", 350: "Teleport"}
SUBJECTS = gate.SUBJECTS


def child(parent):
    files = LAB.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    require(
        cfg["rules"]["Iron Golem"]["row"]["size"] == ["L"],
        "not the inherited Large shell",
    )
    for n, name in SPELLS.items():
        row = field.burden_sheets.read("spells/spells-xphb.json")["spell"][n]
        require(row["name"] == name and row["source"] == "XPHB", "spell moved")
        cfg["rules"][name] = {
            "ref": f"5etools-src/data/spells/spells-xphb.json#/spell/{n}",
            "row": row,
            "sha256": digest(row),
        }
    files["workshop.json"] = encode(cfg)
    files["pursuit_lane.mjs"] = (HERE / "pursuit_lane.mjs").read_bytes()
    install(
        files,
        "burden_move.mjs",
        [("let hands=2, mass=0;", "let hands=2, mass=bag.shard??0;")],
    )
    install(
        files,
        "workshop.mjs",
        [
            ("openWorkshop({hold,", "openWorkshop({plan,hold,"),
            ("extend?.({hold,", "extend?.({plan,hold,"),
            (
                "  const gather=cast(",
                (HERE / "pursuit_cast.js.inc").read_text() + "  const gather=cast(",
            ),
            ("adapters:[gather,", "adapters:[partyHop,cornerHop,veilPass,hush,gather,"),
            ("return {where,followup,", "return {collect,where,followup,"),
            (
                "    const id=session.start(q);",
                """    if(phase==='segment')exit.noteAttempt(q.attempt);
    const id=session.start(q);""",
            ),
        ],
    )
    # No wards cast through the bend. An actual strike in line of sight
    # still permits Shield against a pursuing ordinary construct.
    install(
        files,
        "burden_reaction.mjs",
        [("c.at(id)!=='13'", "!['13','passage-13','retreat-safe'].includes(c.at(id))")],
    )
    install(
        files,
        "life_guard.mjs",
        [
            (
                "(id==='rogue')===(t==='rogue')",
                "c.session.position(id).at===c.session.position(t).at",
            )
        ],
    )
    install(
        files,
        "aftermath_shop.mjs",
        [
            (
                "(id==='rogue')===(t==='rogue')",
                "c.session.position(id).at===c.session.position(t).at",
            ),
        ],
    )
    files["workshop_exit.mjs"] = (
        b"import {watch,rearGap,intercept,pursuit} from './pursuit_lane.mjs';\n"
        + files["workshop_exit.mjs"]
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "c.route11[Number(from!==r)]:20",
                "c.route11[Number(from!==r)]:(from===r?20:c.plan.tail)",
            ),
            (
                "  const deadline=()=>c.entryAt===null?null:c.entryAt+30;",
                (HERE / "pursuit_chase.js.inc").read_text()
                + """
  const deadline=()=>bell.read().deadline??Infinity;
  let firstClear=null;
  const noteAttempt=d=>{
    if(['dagger-body','dagger-pillar','dispel-pillar','dispel-shell'].includes(d.adapterId))
      bell.note('hostile',clock());
  };""",
            ),
            ("the Huge shell", "the Large shell"),
            (
                "Math.max(0,along(id)-front,front-10-along(id))",
                "rearGap(front,along(id))",
            ),
            (
                "return {at:clock(),disabled:",
                "return {at:clock(),local:localView(),disabled:",
            ),
            (
                "aid.sync();if(c.roster.every(aid.safe)){finish('withdrawn');return;}",
                """aid.sync();
    if(c.roster.every(aid.safe)) {
      if(firstClear===null)firstClear=clock();
      const enemyDue=danger()&&lastPursuit<firstClear;
      if(!enemyDue && c.roster.every(arrived)){finish('regrouped');return;}
      if(!enemyDue && clock()>=deadline()+12){finish('separated');return;}
    }""",
            ),
            (
                "if(++round===5)atLimit=snapshot();",
                "++round;if(clock()===deadline())atLimit=snapshot();",
            ),
            ("if(round===10)", "if(round===12)"),
            (
                "    if(id===MAGE&&(start=npc.beginMage(round))){",
                "    stood=false;\n    if(id===MAGE&&(start=npc.beginMage(round))){",
            ),
            ("bodyProne=false;logAt", "bodyProne=false;stood=true;logAt"),
            (
                "    const targets=visible(id),out=[];",
                """    const follow=pursuitTurn(id);
    if(follow)return [follow];
    const targets=visible(id),out=[];""",
            ),
            (
                "    return {kind:able(id)&&(at(id)!==SAFE||c.roster.some(t=>at(t)===SAFE&&!actor(t).hp&&!actor(t).dead))?",
                """    const needsAid=c.roster.some(t=>site(t)===site(id)&&!actor(t).hp&&!actor(t).dead);
    return {kind:able(id)&&(at(id)!==SAFE||landing(id)||needsAid)?""",
            ),
            (
                "    if(!choice||choice.move==='wait')",
                """    if(choice?.move==='north'||choice?.move==='track')return pursue(id,choice);
    if(!choice||choice.move==='wait')""",
            ),
            (
                "    const w=world();\n    if(livingShell(SHELL,w)&&ordinaryReaction",
                """    const w=world();
    if(at(id)==='passage-13'&&ordinaryReaction&&following()&&pursuitFront>=20 &&
       position(id)-pursuitFront<=10 && position(id)+Math.min(left,20+c.plan.tail-position(id))-pursuitFront>10)
      return SHELL;
    if(livingShell(SHELL,w)&&ordinaryReaction""",
            ),
            (
                "stats.sword(id,distance(enemy,id));",
                "stats.sword(id,at(id)==='passage-13'?Math.max(5,position(id)-pursuitFront):distance(enemy,id));",
            ),
            (
                "      opened=true;left-=entry.feet;",
                """      bell.note('gate',clock());bell.note('engaged',clock());
      opened=true;left-=entry.feet;""",
            ),
            (
                "      const ids=target?[id,target]:[id];",
                """      const ids=target?[id,target]:[id];
      recordLoss(id,edge);""",
            ),
            (
                "    return {activeLoad:aid.subject",
                "    return {watch:bell.read(),finishState:localView(),activeLoad:aid.subject",
            ),
            (
                "  return {extra:support.extra,",
                "  return {noteAttempt,extra:support.extra,",
            ),
        ],
    )
    install(
        files,
        "workshop_exit_policy.mjs",
        [
            (
                "['Blight','Fire Bolt','Sword','Poison Breath','wait']",
                "['north','track','Blight','Fire Bolt','Sword','Poison Breath','wait']",
            )
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = gate.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "    hold:q.hold,route11:",
                "    plan:{clock:q.clock,chase:q.chase,narrow:q.narrow,tail:q.tail},hold:q.hold,route11:",
            ),
            (
                "{wizard:'pillar-west',cleric:'pillar-west',warlock:'pillar-west'}",
                "{wizard:q.pillar,cleric:q.pillar,warlock:q.pillar}",
            ),
            (
                "  mark('end-veil');",
                "  assert.equal(m(caster).actor.con,'Invisibility');m(caster).actor.con='';mark('end-veil');",
            ),
            (
                "  round(caster,()=>{\n    const rank=caster==='warlock'?5:4;",
                (HERE / "pursuit_deploy.js.inc").read_text()
                + "  round(caster,()=>{\n    const rank=caster==='warlock'?5:4;",
            ),
            (
                "  prefix.screen.end=now();",
                """  prefix.screen.end=now();assert.equal(m(caster).actor.con,'Invisibility');m(caster).actor.con='';
  // The rear traveller closes the unlatched leaf after crossing. Only
  // the first traveller spent an interaction opening it on this turn.
  prefix.doors.push([now()-6*Math.ceil(q.deploy/pace),'11a-south','close-behind']);
  }""",
            ),
            ("'13-west','shut'", "q.east?'13-east':'13-west','shut'"),
            (
                "    spend(find('Lay on Hands'));",
                (HERE / "pursuit_decide.js.inc").read_text()
                + "    spend(find('Lay on Hands'));",
            ),
            (
                "    let decision = route('advance',t.round,id,",
                "    let decision = route('advance',id==='rogue'?t.round:t.round-q.shift,id,",
            ),
            ("by:24,cost:6", "by:(q.limit-1)*6,cost:6"),
            (
                "    switch (decision) {",
                """    if(together){
      if(!leave&&decision.startsWith('work')&&spell)attempt();
      else spend(find('life-dodge'));
      h.end();return;
    }
    switch (decision) {""",
            ),
            (
                "t.round >= 4 ? 'withdraw-dash'",
                "t.round >= q.limit-1 ? 'withdraw-dash'",
            ),
            (
                "  observation.post=h.followup();",
                """  observation.watch=r.watch;
  observation.finishState=r.finishState;
  observation.expenditure=r.world.events.filter(e=>e.kind==='cast');
  observation.post={meeting:Object.values(observation.sites).every(k=>k==='11a')?
    Math.max(...r.withdrawal.arrivals.map(v=>v.at)):null};""",
            ),
            (
                "{q,post:b.post,final:b.final",
                "{q,watch:b.watch,finishState:b.finishState,expenditure:b.expenditure,post:b.post,final:b.final",
            ),
            (
                "['threshold','cunning-dash'",
                "['last-sight','north','pursuit','panel','threshold','cunning-dash'",
            ),
        ],
    )
    return files


def schedule():
    for who in SUBJECTS:
        for plan in ("two", "now", "one", "after"):
            for method in ("walk", "linked"):
                yield who, plan, method, "west"
        yield who, "two", "rally", "west"
        for opt in ("hold", "wide", "veil"):
            yield who, "two", "walk", opt


def sample(who, plan, method, opt, n=field.N):
    delay = 2 if plan == "after" else 0
    return [
        {
            **q,
            "gate": plan,
            "method": method,
            "condition": opt,
            "limit": 5 + delay,
            "shift": delay,
            "clock": "gate" if delay else "first",
            "chase": opt != "hold",
            "narrow": opt != "wide",
            "border": opt == "veil",
            "east": opt == "east",
            "pillar": "pillar-east" if opt == "east" else "pillar-west",
            "tail": 40 if opt == "east" else 20,
            "deploy": 130 if opt == "east" else 110,
        }
        for mode in grid_policy.MODES
        for q in gate.sample(who, "two" if delay else plan, mode, n)
    ]


def run(root, out, workers=1, pilot=False):
    require(
        not out.exists()
        and not out.is_relative_to(ROOT)
        and not root.is_relative_to(ROOT),
        "fresh external directory required",
    )
    out.mkdir(parents=True)
    config = json.loads((root / "entry/complete.json").read_bytes())
    require(not config["pilot"], "partial parent")
    entry = LAB.base.seal(out, driver()) / "driver.mjs"
    sealed = {}
    for who in SUBJECTS[:1] if pilot else SUBJECTS:
        base = root / "all/bases/workshop_exit" / config["actors"][who]
        verify_bundle(base, base.name)
        sealed[who] = child(base)
    results = []
    for key in schedule():
        who = key[0]
        if who not in sealed:
            continue
        qs = sample(*key, n=2 if pilot else field.N)
        batch = field.execute(entry, sealed[who], qs, workers)
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(batch))
        results.append([name, digest(batch)])
        print(name, len(batch), flush=True)
    for path in [*sealed.values(), entry.parent]:
        verify_bundle(path, path.name)
    write(
        out / "complete.json",
        encode(
            {
                "versions": {k: v.name for k, v in sealed.items()},
                "driver": entry.parent.name,
                "pilot": pilot,
                "rankEligible": False,
                "results": results,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.root.resolve(), args.out.resolve(), args.workers, args.pilot)
