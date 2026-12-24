"""Case follow-up. Trade one real hour / one caster's own slot for an extra chance."""

import sys
from pathlib import Path

from . import rejoin as main
from . import rejoin_boost as early
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    p = root / "vault" / early.PARENT
    if not p.exists():
        p = main.build(root)
    require(p.name == early.PARENT, "wrong response")
    f = opened(p)
    m = "doomvault.mjs"
    anchor = "  adapters.push(mutation('short-rest'"
    change(
        f,
        m,
        [
            (
                anchor,
                """  function respite(id){
    return proposal.breathe&&id==='wizard'&&at(id)==='area31'&&clock()+3600<horizon&&bookAlert===0&&insideSeconds+3600<14400&&
      full.view(id).laboratoryCeasefire&&!full.view(id).enemies.some(e=>!e.down||e.unstable)&&
      onPerson('wizard-book',id)&&pcIds.some(k=>k!==id&&at(id)===at(k)&&able(k)&&!resting(k)&&full.visible(id,k));
  }
"""
                + anchor,
            ),
            (
                "['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))",
                """((['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId)))||respite(o.actorId))""",
            ),
        ],
    )
    file = "doomvault_approach_policy.mjs"
    anchor = "      const waited=p.lookout(id,options.quietClock);"
    change(
        f,
        file,
        [
            (
                anchor,
                """      if(options.breathe)p.waitRound(); // finish the move before reserving the hour
      if(options.breathe&&p.view(id).attempts.some(is('short-rest'))){
        options.check('rest');
        p.rest([id]);options.check('recovery');
      }
      const already=p.view(id).visible.people.some(g=>g.id==='kelson'&&g.conscious);
      const waited=already?'update':p.lookout(id,options.quietClock);""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = (
        main.driver()
        .replace("proposal:{skipRise:", "proposal:{breathe:q.breathe,skipRise:")
        .replace(
            "reachLaboratory(p,{check,", "reachLaboratory(p,{check,breathe:q.breathe,"
        )
    )
    s = s.replace("let rescue;", "let rescue,castSelf;").replace(
        " rescue=q.recovery;", " rescue=q.recovery;castSelf=q.castSelf;"
    )
    anchor = " let worst=0;"
    require(s.count(anchor) == 1, "unmatched gate")
    s = s.replace(
        anchor,
        """ if(!phase.stop&&!phase.support&&castSelf&&id===W&&!current().visible.enemies.some(e=>!e.down||e.unstable)){
   let spent=null;
   p.turn(W,v=>{
     if(spent)return null;
     spent=v.attempts.filter(d=>d.adapterId==='cast-dispel-magic'&&d.route==='slot'&&d.target===name)
        .sort((d,e)=>d.rank-e.rank)[0]??null;
     return spent;
   });
   if(spent)phase.backup=spent.rank;
 }
"""
        + anchor,
    )
    return s.replace(
        "branch.push({stage,",
        "branch.push({hd:day.party.actors.map(m=>m.actor.hd),stage,",
    ).replace(" return {q,branch,", " return {q,rests:r.restReceipts,branch,")


def cases(records):
    for v in records.values():
        if v["stop"] != "Kelson":
            continue
        for breathe, castSelf in ((False, True), (True, False), (True, True)):
            yield v["q"] | {
                "white": "recover",
                "passKey": True,
                "quietClock": False,
                "breathe": breathe,
                "castSelf": castSelf,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    main.execute(
        root, int(sys.argv[2]), code, driver(), "breathing", list(cases(main.frozen()))
    )
