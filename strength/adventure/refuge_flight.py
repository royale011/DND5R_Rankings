"""Use the earned retreat window. A living enemy cannot be removed as a casualty."""

import json
import sys
from pathlib import Path

from . import refuge_recheck as late
from . import refuge_trial as camp
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "e3c1432e9bc999a1c1dd181727d4054768cf300d15501d48a500765670d307c3"


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = late.build(root)
    require(b.name == PARENT, "changed flight")
    f = opened(b)
    change(
        f,
        camp.ROOM,
        [
            (
                "  function newArrival(ordinary,yes){",
                """  let turned=null;
  function withdraw(npcAction,yes,adapters,mutation){
    // A compulsory condition effect at the next actual movement window.
    // The incapacitated actor never declares an action or regains a reaction.
    adapters.push(mutation('ward-flee',turnRefCleric,{
      world(ctx){
        const id=ctx.attempt.id;
        if(!turned||id!==turned.id||!body(id).hp||!body(id).incapacitated||
           at(id)!==threshold||body(id).speed<30||clock()!==turned.at+6||
           session().nextOwnTurnAt(id)>clock())throw Error('no forced movement');
        return yes([move([id],threshold,stage)],{id,feet:30,deadline:turned.end});
      },apply(ctx,{payload:d}){note('relief-flee',d);}
    }));
    npcAction('ward-return',turnRefCleric,id=>turned&&id===turned.id&&at(id)===stage&&
       body(id).speed>=30&&able(id)?[{}]:[],
       ctx=>yes([move([ctx.actorId],stage,threshold)]),
       ctx=>note('relief-back',{id:ctx.actorId,feet:30,since:turned.at}),'movement');
  }
  function retreatTick(){
    if(!turned)return;
    const id=turned.id;
    if(at(id)===threshold&&clock()===turned.at+6){
      const s=session();
      s.schedule({at:clock(),adapterId:'ward-flee',sourceRef:turnRefCleric,id});
      s.advanceTo(clock());
      if(at(id)!==stage)throw Error('no actual flight');
      return;
    }
    if(clock()<turned.end&&able(owner))return;
    body(id).incapacitated=false;body(id).rev++;
    note('relief-expire',{id,since:turned.at,duration:clock()-turned.at});
    if(opt.reappear){
      act(id,['ward-return']);
      if(at(id)!==threshold)throw Error('missed return');
      if(intruders.some(i=>able(i)&&visible(id,i)))combatAt=clock();
    }
    turned=null;
  }
  function newArrival(ordinary,yes){""",
            ),
            (
                "    newArrival(ordinary,yes);",
                "    newArrival(ordinary,yes);\n    withdraw(npcAction,yes,adapters,mutation);",
            ),
            (
                "        body(h.id).incapacitated=true;body(h.id).rev++;drivenOff=true;",
                """        if(turned||at(h.id)!==threshold||kind(h.id)!=='Dread Warrior')throw Error('unverified withdrawal');
        body(h.id).incapacitated=true;body(h.id).rev++;drivenOff=true;
        turned={id:h.id,at:clock(),end:clock()+60};
        enqueue(clock()+6);enqueue(turned.end);""",
            ),
            ("      tickExile();", "      tickExile();\n      retreatTick();"),
            (
                "incoming.some(i=>!body(i).dead)",
                "incoming.some(i=>inCourt(i)&&!body(i).dead)",
            ),
            (
                "incoming.some(g=>!body(g).dead)||!able(owner)",
                "incoming.some(g=>inCourt(g)&&!body(g).dead)||!able(owner)",
            ),
        ],
    )
    change(
        f,
        camp.POLICY,
        [
            (
                "    if(me().visible.drivenOff)return 'retreating guards';",
                """    if(me().visible.drivenOff&&seenRetreat===null){
      seenRetreat=p.result().at;
      p.waitRound();
      if(!danger(me()))break;
      continue;
    }""",
            ),
            ("  let entered=false;", "  let entered=false,seenRetreat=null;"),
            (
                "  options.check('all present');",
                """  options.check('all present');
  if(seenRetreat!==null){
    // Both versions observe through the same minute. No future destination is disclosed.
    if(me().now>=seenRetreat+60)return 'late regroup';
    while(p.result().at<seenRetreat+60)p.waitRound();
    options.check('end of ward');
    for(let i=0;i<12&&danger(me())&&up(p,id);i++){
      for(const who of team)if(up(p,who))p.turn(who,v=>respond(who,v,s=>s.visible.enemies.filter(t=>!t.down)));
      if(danger(me())&&up(p,id))p.waitRound();
    }
    if(!team.some(i=>up(p,i)))p.lastChance();
    if(team.some(i=>!up(p,i)||danger(p.view(i))))return 'new engagement';
  }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return late.driver().replace(
        "proposal:{repeat:q.repeat", "proposal:{reappear:q.reappear,repeat:q.repeat"
    )


def cases(root, inputs):
    for q in late.cases(root, inputs):
        v = json.loads((root / "again" / (digest(q) + ".json")).read_bytes())
        if v["stop"] == "retreating guards":
            for value in (False, True):
                yield q | {"reappear": value}


if __name__ == "__main__":
    p = Path(sys.argv[1])
    b = build(p)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        p, int(sys.argv[2]), b, driver(), "retreat", list(cases(p, rejoin.frozen()))
    )
