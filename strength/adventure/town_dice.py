"""1A-specific Hit Die choice for the classless seat. Do not rewrite historical runs."""

from . import town_runs as town


def patch(files):
    slot = "adventure/martial_resources.mjs"
    if "adventure/ordinary_seat.mjs" not in files:
        return
    files[slot] = b"import {labelled} from './well_dice.mjs';\n" + files[slot]
    town.change(
        files,
        slot,
        [
            (
                "    epoch++;\n    return {ok:true,evidence:{method:'in-place source martial recovery'",
                """    let spent=0;
    if(!long&&p.cls==='Ref'){
      check(p.hitDieFaces===8&&p.hitDieCount===p.level&&Number.isInteger(actor.hd)&&actor.hd<=p.hitDieCount,'not the ordinary seat');
      const where=req.period.site;
      const scope=where==='junction'?'rest':'rest/'+where;
      const stream=labelled(dice,scope,0,id,'short');
      while(actor.hp>0&&actor.hd>0&&actor.hp<p.hp-2){
        const before=actor.hp,old=actor.hd,die=stream.die(p.hitDieFaces);
        --actor.hd;++spent;
        actor.hp=Math.min(p.hp,before+Math.max(1,die+p.stat[2]));
        (actor.refRestLog??=[]).push({at:req.at,scope,before,old,die,modifier:p.stat[2],max:p.hp,hp:actor.hp,hd:actor.hd});
      }
    }
    epoch++;
    return {ok:true,evidence:{method:'in-place source martial recovery'""",
            ),
            (
                "resources:recovered,hitDiceSpent:0",
                "resources:recovered,hitDiceSpent:spent",
            ),
        ],
    )
    town.change(
        files,
        town.LOG,
        [
            (
                "  return {q,",
                "  return {q,refDice:t.party.actors[0].actor.refRestLog??[],",
            )
        ],
    )
