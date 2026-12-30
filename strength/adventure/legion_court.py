"""Extend the old courtyard observation. Record any newly reached crossing separately."""

import sys
from pathlib import Path

from . import legion_draw as table
from . import legion_field as field
from . import legion_gate as gate
from . import legion_stock as stock
from . import roving, roving_alert
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    f = opened(gate.build(root))
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            ("if(!fight(p,{rounds:10,evade:", "if(!fight(p,{rounds:40,evade:"),
            (
                "    if(lastCourtHostile)return 'occupied return';",
                """    if(lastCourtHostile){
      // Kelson has been helped. The group knows to search but has no
      // advance knowledge of the result behind a particular closed door.
      if(!party.every(g=>where(p,g)==='area31'&&p.view(g).own.state.hp))return 'no safe formation';
      if(!march(p,['area31','survey-north'],party,vigil))return 'return contested';
      if(!fight(p,{rounds:40}))return 'second court';
      if(!party.every(g=>where(p,g)==='survey-north'&&p.view(g).own.state.hp))return 'court casualties';
      if(!march(p,['survey-north','area31'],others.slice(0,3)))return 'guard detail';
      function vigil(g,v){
        if(v.visible.enemies.some(e=>!e.down))return respond(g,v,x=>x.visible.enemies.filter(e=>!e.down));
        return null;
      }
    }""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "    const rolled=!covering.length,",
                """    if(group.kind==='unbound')throw Error('resolve table first');
    const rolled=!covering.length,""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return gate.driver().replace(
        "return {q,cure,",
        """const court=r.positions.filter(e=>['wizard','cleric','rogue','warlock','kelson','evoker'].includes(e.id)||e.id.startsWith('cell-')||e.id.startsWith('apprentice'));
 const approachSteps=audit.filter(e=>e.type==='completion'&&['walk','dash','stand','cast-healing-word','2e-guard-move'].includes(e.adapterId)).map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.to??e.declaration?.target??null]);
 return {q,court,approachSteps,cure,""",
    )


def cases(rows):
    for (mode, l, s), v in sorted(rows.items()):
        if mode != "post" or v["stop"] not in ("courtyard", "occupied return"):
            continue
        q = v["q"]
        require(not roving.first(v), "prior return")
        e = roving_alert.Occasion("party", "g31-g33", 0, "hall", "outpost", 0, 0, True)
        if roving_alert.draw(e, l, s)["kind"] == "thayan" and sum(
            roving.face(q, i) for i in (2, 3)
        ) not in (3, 4):
            # This stratum needs additional enemies only if a return actually occurs.
            group = "unbound"
            people = []
        else:
            group, roll = table.draw(q, e)
            people = table.column(group, roll)
        detail = {
            "people": people,
            "kind": group,
            "rule": "vacant",
            "formation": "standard",
        }
        yield stock.refill(
            field.adapt(
                q
                | {
                    "lag": 3600,
                    "dispatch": mode,
                    "detail": detail,
                    "aim": True,
                    "recovery": "retry",
                },
                "ending",
            )
        )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    gate.handoff_door.execute(
        root, int(sys.argv[2]), code, driver(), "longer", cases(roving.sources())
    )
