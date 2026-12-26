"""Compare NPC groups without changing other rolls or paying for extra turns."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import captive_initiative, triboar_focus
from . import raiders_duty as raid
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import encode

HERE = Path(__file__).parent
COMBAT = "runtime/standard/tier-adventure-days/trial/combat.mjs"
STANDARD = (
    "chase/same",
    "guard/same",
    "route/same",
    "pass/same",
    "pass/same/individual",
    "pass/same/type",
)
SPELLS = ("pass/south", "pass/fire", "pass/team", "pass/focus", "pass/both")


def alter(parent, root):
    third = triboar_focus.alter(parent, root)
    files = opened(third)
    files["adventure/raid_initiative.mjs"] = (
        HERE / "raiders_initiative.mjs"
    ).read_bytes()
    files["adventure/raid_initiative.json"] = encode(captive_initiative.authority())
    files[raid.FILE] = (
        b"import {makeOrder} from './raid_initiative.mjs';\n" + files[raid.FILE]
    )
    change(
        files,
        raid.FILE,
        [
            ("['chase','guard','route']", "['chase','guard','route','pass']"),
            ("if(policy!=='route'||", "if(!['route','pass'].includes(policy)||"),
            (
                "const choices=[], chasing=",
                "const unitRolls=[];\n const choices=[], chasing=",
            ),
            ("raid:()=>choices,", "unitRolls:()=>unitRolls,raid:()=>choices,"),
            (
                "dispatch:{sceneInitiative:true,onTurn:pcTurn",
                """dispatch:{sceneInitiative:true,
      rollUnit:makeOrder(process.env.RAID_UNITS,rows,unitRolls),onTurn:pcTurn""",
            ),
            (
                "n<count&&able(r.actor)&&!target.actor.dead;n++){strike(r,target);",
                """n<count&&able(r.actor)&&!target.actor.dead;n++){
      if(n&&policy==='pass'&&r.kind==='Orog'&&target.job==='civilian'&&target.actor.hp===0){
        seenDecision('down',r,{target:target.id});
        break;
      }
      strike(r,target);""",
            ),
        ],
    )
    change(
        files,
        COMBAT,
        [
            (
                "if(o.sceneInitiative&&e.ownerPC!==undefined)e.order=initiatives.get(e.ownerPC);else {",
                """if(o.sceneInitiative&&e.ownerPC!==undefined)e.order=initiatives.get(e.ownerPC);
        else if(o.sceneInitiative&&o.rollUnit)e.order=o.rollUnit(i,dice);
        else {""",
            )
        ],
    )
    return seal(root / "programs", files)


def driver():
    return (
        raid.driver()
        .replace(
            "  process.env.STREET_AREA=arts;",
            """  process.env.RAID_UNITS=limit==='continue'?'units':limit;
  process.env.STREET_ORDER=arts==='both'?'both':'regular';
  process.env.STREET_AREA=arts==='both'?'same':arts;""",
        )
        .replace(
            "    extended, decisions:",
            """    unitRolls:h.referee.registry.unitRolls(),
    ranks:h.referee.registry.rows.map(x=>[x.id,x.e.order]),
    extended, decisions:""",
        )
    )


def cases(source, base, root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external root")
    root.mkdir(parents=True, exist_ok=True)
    runner = root / "raid.mjs"
    if not runner.exists():
        runner.write_text(driver())
    require(runner.read_text() == driver(), "observer mismatch")
    versions = {}
    for q, folder, _, where in raid.cases(source, base, root.parent / "s0"):
        if folder not in versions:
            versions[folder] = alter(folder, root)
        dest = versions[folder]
        yield q, dest, where, root / "results" / dest.name / where.name


if __name__ == "__main__":
    source, base, root = map(Path, sys.argv[1:4])
    plans = {"s1": STANDARD, "s2": SPELLS}[root.name]
    raid.run(
        source,
        base,
        root,
        int(sys.argv[4]),
        int(sys.argv[5]) if len(sys.argv) > 5 else 0,
        plans,
        cases,
    )
