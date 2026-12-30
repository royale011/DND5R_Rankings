"""2E. Change the bedside decision before the short rest. Reuse the actual encounter."""

import sys
from pathlib import Path

from . import cloud_custody as base
from . import rejoin, roving
from . import sentinel_channel as channel
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "744fc73589ed34dfbe35feebae62047da077e81d5ab086d7709694c3655a817b"
DAY = "doomvault.mjs"
POLICY = "doomvault_approach_policy.mjs"
ROOM = "doomvault_approach.mjs"
ROSTER = ("wizard", "cleric", "warlock", "rogue")


def sources():
    look = {
        "actions.json": ["/action/6", "/action/21"],
        "variantrules.json": ["/variantrule/" + str(i) for i in (24, 117, 195, 225)],
        "conditionsdiseases.json": ["/condition/11", "/condition/29"],
        roving.BOOK: [
            roving.ZONE + x
            for x in (
                "/9/entries/5/entries/1",
                "/9/entries/5/entries/2",
                "/5/entries/8",
                "/5/entries/6",
                "/5/entries/7",
            )
        ],
    }
    x = {f + "#" + p: read(f, p) for f, ps in look.items() for p in ps}
    require(
        [k["name"] for k in x.values()]
        == [
            "Dash",
            "Help",
            "Carrying Capacity",
            "Grappling",
            "Short Rest",
            "Unarmed Strike",
            "Grappled",
            "Unconscious",
            "31. Undying Laboratory",
            "32. Wizards' Court",
            "Character Death",
            "Resting",
            "Random Encounters",
        ],
        "changed originals",
    )
    return x


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = base.build(root)
    require(b.name == PARENT, "wrong starting group")
    f = opened(b)
    f["refuge.json"] = encode(sources())
    change(
        f,
        DAY,
        [
            (
                "  function lookout(id,quietClock=false){",
                (HERE / "refuge_drag.js.inc").read_text()
                + "\n  function lookout(id,quietClock=false){",
            ),
            (
                "ordinary('walk',REF,o=>current(o.actorId)?edges.filter(e=>e.from",
                "ordinary('walk',REF,o=>current(o.actorId)?edges.filter(e=>!e.carryOnly&&e.from",
            ),
            (
                "turnLease={actorId:id,at:clock(),movement:body(id).p?.speed??npc.get(id).speed,moved:0}",
                "turnLease={actorId:id,at:clock(),movement:grasp?.mode==='heavy'&&id===mover?5:body(id).p?.speed??npc.get(id).speed,moved:0}",
            ),
            (
                "turnLease.movement+=body(ctx.actorId).p?.speed??npc.get(ctx.actorId).speed",
                "turnLease.movement+=grasp?.mode==='heavy'&&ctx.actorId===mover?5:body(ctx.actorId).p?.speed??npc.get(ctx.actorId).speed",
            ),
            (
                "exits:edges.filter(e=>e.from",
                "exits:edges.filter(e=>!e.carryOnly&&e.from",
            ),
            (
                "if(clock()>=14436)notes('new-recovery'",
                "if(id==='cleric'||id==='kelson')notes('ward-clock',{actor:id,due});\n          if(clock()>=14436)notes('new-recovery'",
            ),
        ],
    )
    # Room membership must be checked before applying any courtyard coordinate.
    change(
        f,
        ROOM,
        [
            (
                "const occupiedSquare=g=>formation&&area(g)==='32'?depth(g):undefined;",
                "const occupiedSquare=g=>formation&&area(g)==='32'?depth(g):undefined;\n  const inCourt=g=>area(g)==='32';",
            ),
            (
                "candidates.filter(g=>!body(g).dead&&inside(coords(g))",
                "candidates.filter(g=>inCourt(g)&&!body(g).dead&&inside(coords(g))",
            ),
            (
                "pcIds.filter(g=>!inside(coords(g)))",
                "pcIds.filter(g=>inCourt(g)&&!inside(coords(g)))",
            ),
            (
                "if(mist&&!body(id).dead&&inside(coords(id)))",
                "if(mist&&inCourt(id)&&!body(id).dead&&inside(coords(id)))",
            ),
            (
                "g!==id&&able(g)&&eqCell(to,coords(g))",
                "g!==id&&inCourt(g)&&able(g)&&eqCell(to,coords(g))",
            ),
            (
                "pcIds.some(g=>eqCell(coords(g),to))",
                "pcIds.some(g=>inCourt(g)&&eqCell(coords(g),to))",
            ),
            (
                "const occupied=[...pcIds].filter(g=>g!==id)",
                "const occupied=[...pcIds].filter(g=>g!==id&&inCourt(g))",
            ),
            (
                "const squares=()=>Object.fromEntries([...pcIds,...incoming].map",
                "const squares=()=>Object.fromEntries([...pcIds,...incoming].filter(inCourt).map",
            ),
            (
                "places:new Map(pcIds.map(i=>[i,seats[i]]))",
                "places:new Map(pcIds.filter(inCourt).map(i=>[i,seats[i]]))",
            ),
            (
                "if(!formation||!pcIds.includes(id)||!current(id)",
                "if(!formation||!pcIds.includes(id)||!inCourt(id)||!current(id)",
            ),
        ],
    )
    text = f[POLICY].decode()
    start = text.index(
        "  const awake=()=>view().visible.people",
        text.index("export function afterCall("),
    )
    tail = text[start:]
    require(
        tail.endswith("}\n")
        and tail.count("  if(!march(p,['area31','g31-rim'],crew))") == 1,
        "changed testimony",
    )
    extra = (
        "function testimony(p,options,leader,crew){\n  const view=()=>p.view(leader);\n"
        + tail
    )
    extra = extra.replace(
        "  if(!awake()){",
        "  if(!awake()&&up(p,'cleric'))selectWord(p,'kelson');\n  if(!awake()){",
        1,
    )
    insert = (HERE / "refuge_policy.js.inc").read_text() + "\n" + extra
    change(
        f,
        POLICY,
        [
            (
                "function answerAlarm(p,hears){",
                insert + "\nfunction answerAlarm(p,hears){",
            ),
            (
                "    options.check('patient');\n    const id='wizard';",
                "    options.check('patient');\n    if(options.refuge!=='court'&&options.refuge&&!told)return secureWard(p,options);\n    const id='wizard';",
            ),
            (
                "const awake=()=>party.filter(g=>p.view(g).own.state.hp);",
                "const awake=()=>party.filter(g=>where(p,g)==='area32'&&p.view(g).own.state.hp);",
            ),
            (
                "for(const id of party)p.fogTurn(id,v=>strategy(id,v));",
                "for(const id of party)if(where(p,id)==='area32')p.fogTurn(id,v=>strategy(id,v));",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = base.driver()
    s = s.replace(
        "proposal:{fireOnly:q.fireOnly", "proposal:{refuge:q.refuge,fireOnly:q.fireOnly"
    )
    s = s.replace(
        "const watches=[];let stop=reachLaboratory(p,{check,",
        "const watches=[];const settings={refuge:q.refuge,check,",
    )
    s = s.replace(
        "quiet:q.policy==='quiet'});\n if(stop)stop=fallenWindow",
        "quiet:q.policy==='quiet'};let stop=reachLaboratory(p,settings);\n if(stop&&q.refuge==='court')stop=fallenWindow",
    )
    s = s.replace(
        " if(stop==='requested'&&sender){",
        """ if(settings.finishedBy&&!stop){
   const i=settings.finishedBy;
   if(!gateWork(p,'g31',q.kind,phases,i))stop='first rim';
   else if(!returnToOutpost(p,i))stop='outpost';
   else if(!gateWork(p,'g33',q.kind,phases,i))stop='second rim';
   else stop=deliverRoute(p,i);
 }else if(stop==='requested'&&sender){""",
    )
    # The current holder may have regained consciousness and stood up, but
    # an item dropped on collapse still has to be collected in person.
    s = s.replace(
        " const ask=p.view(W),answer=p.view(A);",
        """ const beforeKey=p.view(W);
 if(name==='g33'&&beforeKey.own.state.hp&&beforeKey.visible.at==='g33-rim'&&
    !carries(beforeKey,key)&&!beforeKey.visible.enemies.some(e=>!e.down)){
   if(select(p,W,'take',{item:key}))checkPoint(p,W,'recovered at rim');
 }
 const ask=p.view(W),answer=p.view(A);""",
    )
    s = s.replace(
        "let rescue,permitAdvice;",
        """function checkPoint(p,id,reason){
      const v=p.view(id);
      if(!v.own.state.hp||!carries(v,key))throw Error(reason);
    }
let rescue,permitAdvice;""",
    )
    s = s.replace(
        " return {q,fog,fogCosts,",
        """ const ward=r.history.filter(e=>e.kind.startsWith('ward-')||e.kind==='stable-recovery');
 const payments=audit.filter(e=>e.type==='completion'&&['ward-haul','ward-grip','dash'].includes(e.adapterId)).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.to??null]);
 const stored={ward,payments,leader:settings.finishedBy??null};
 return {q,stored,fog,fogCosts,""",
    )
    require(
        "stored,fog" in s
        and "settings.finishedBy&&!stop" in s
        and "let stop=reachLaboratory(p,settings)" in s,
        "wrong bridge",
    )
    return s


def cases(inputs):
    witnessed = {(q["retry"], q["lane"]) for q in channel.cases(inputs)}
    for x in channel.candidates(inputs):
        q = channel.trials(x)
        # This is only the return draw. Actual alert must still match at the rim.
        if (x["retry"], x["lane"]) not in witnessed:
            q["returnGroup"] = q["detail"]
        for shelter in ("court", "lab"):
            yield q | {
                "close": False,
                "feature": "plain",
                "origin": "middle",
                "answer": "move",
                "higher": True,
                "rule": "edge",
                "fireOnly": False,
                "fresh": False,
                "refuge": shelter,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "refuge", list(cases(rejoin.frozen()))
    )
