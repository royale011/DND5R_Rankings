"""Payment before anyone opens the return gate. No reference to the next room."""

import json
import sys
from pathlib import Path

from . import legion_field as field
from . import legion_stock as stock
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import ROOT, sha
from .validation import digest, encode

PARENT = "1acf5bcaa8726838feb81e01c87bd350e4270761c60b68b9b71a1f6b8ab92dac"
CURE = "d4a7307827bbabaa9a876010c59b0e07647a60c170dce2fadf7ba94ea15752ba"


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = stock.build(root)
    require(path.name == PARENT, "wrong supplies")
    f = opened(path)
    source = "spells/spells-xphb.json"
    row = read(source, "/spell/86")
    require(row["name"] == "Cure Wounds" and digest(row) == CURE, "treatment changed")
    packet = json.loads(f["doomvault.json"])
    local = "5etools-src/data/" + source
    packet["rules"][row["name"]] = {
        "row": row,
        "ref": local + "#/spell/86",
        "sha256": CURE,
        "documentSha256": sha((ROOT / local).read_bytes()),
    }
    f["doomvault.json"] = encode(packet)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "for(const spell of ['Healing Word','Dispel Magic'])",
                "for(const spell of ['Healing Word','Dispel Magic','Cure Wounds'])",
            ),
            (
                "const targets=spell==='Healing Word'?",
                """const targets=spell==='Cure Wounds'?(o.actorId==='cleric'&&at(o.actorId)==='g31-rim'?[o.actorId]:[]):spell==='Healing Word'?""",
            ),
            (
                "    },resolve(ctx){need(ctx.paid,'unpaid Doomvault spell');",
                """    },resolve(ctx){need(ctx.paid,'unpaid Doomvault spell');
      if(spell==='Cure Wounds'){
        const {rank,target}=ctx.attempt;
        need(target===ctx.actorId&&target==='cleric','not self');
        const mod=body(target).p.prime;
        const faces=Array.from({length:2*rank},()=>lane('self-cure',target).die(8));
        return yes([],{amount:faces.reduce((a,b)=>a+b,mod),faces,mod},[{sourceRef:ref(spell),faces,mod,target}]);
      }""",
            ),
            (
                "      if(spell==='Healing Word'){\n        const id=",
                """      if(spell==='Cure Wounds'){
        const actor=ctx.actorId,a=body(actor),before=a.hp;
        const healed=healAmount(a,payload.amount);
        notes('self-cure',{actor,before,after:a.hp,max:a.p.hp,healed,point:at(actor),...payload});
      }else if(spell==='Healing Word'){
        const id=""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "export function returnToOutpost(p){",
                """export function returnToOutpost(p){
  const medic='cleric';
  const readyToHeal=v=>v.visible.at==='g31-rim'&&v.own.state.hp>0&&
      4*v.own.state.hp<=v.own.state.maxHp&&!v.visible.enemies.some(e=>!e.down);
  if(readyToHeal(p.view(medic))){
    let cast=false;
    p.turn(medic,v=>{
      if(cast||!readyToHeal(v))return null;
      const slots=v.own.state.slots;
      const price=d=>d.rank===3&&slots[2]===1?5.5:d.rank;
      const pay=v.attempts.filter(is('cast-cure-wounds',{target:medic,route:'slot'})).sort((a,b)=>price(a)-price(b))[0];
      cast=!!pay;
      return pay??null;
    });
    if(cast)p.waitRound();
  }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return stock.driver().replace(
        "return {q,stocks,",
        """const cure=r.history.filter(e=>e.kind==='self-cure');
 return {q,cure,stocks,""",
    )


def candidate(base):
    # Frozen starts here have no injury or rescue of the priest between this
    # record and departure. Verify this against each actual return in the audit.
    hp = base["start"]["actors"][1][1]
    return 0 < hp * 4 <= (66 if base["q"]["level"] == 9 else 73)


def actions(q, e):
    return field.TESTS if field.possible(e, q) else ("flex",)


def cases(base):
    for k, e, group, dice, q in field.parent.draw.cases(base):
        if q and candidate(base[k[:3]]):
            for t in actions(q, e):
                yield stock.refill(field.adapt(q, t))


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    field.handoff_door.execute(
        root, int(sys.argv[2]), code, driver(), "cure", cases(field.roving.sources())
    )
