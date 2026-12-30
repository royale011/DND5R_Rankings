"""Walk from the verified last call. A door, a written instruction, and a shipment have separate receipts."""

import sys
from pathlib import Path

from . import burden_sheets as sheet
from . import handoff_door
from . import legion_vigil as base
from . import soul_snapshot as start
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
STYLES = ("survey", "survey-reverse", "carry", "lift")


def build(root):
    prev = root / "vault" / start.CODE
    if not prev.exists():
        prev = base.build(root)
    require(prev.name == start.CODE, "wrong call")
    f = opened(prev)
    place = """  const nextStep=new Map();
  for(const [start,finish,steps] of [['area32','area31',6],['area31','g31-rim',2]]){
    let from=start;
    for(let i=1;i<=steps;i++){
      const to=i===steps?finish:'haul-'+start+'-'+i;
      if(i!==steps)loc(to,'31',B,[0,0,0]);
      nextStep.set(from,to);
      edges.push({id:from+'>'+to,from,to,feet:5,sourceRef:REF});
      from=to;
    }
  }
  initialItems.push({id:'ritual-note',kind:'item',zone:'survey-d'+ward.key.indexOf('A')});
"""
    change(
        f,
        "doomvault.mjs",
        [
            ("  const npc=new Map();", place + "  const npc=new Map();"),
            (
                "  const notedDoors=new Map()",
                (HERE / "soul_journey.js.inc").read_text()
                + "  const notedDoors=new Map()",
            ),
            (
                "initialItems.filter(x=>position(x.id).holder===null",
                "initialItems.filter(x=>(x.id!=='ritual-note'||consulted.has(hereDoor(o.actorId)))&&position(x.id).holder===null",
            ),
            (
                "&&places[e.from].zone===places[e.to].zone&&",
                "&&places[e.from].zone===places[e.to].zone&&!e.to.startsWith('haul-')&&",
            ),
            (
                "sourceSnapshot:party.sourceSnapshot,positions:allActors.map",
                "sourceSnapshot:party.sourceSnapshot,soul:ledger(),positions:allActors.map",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = base.driver()
    before = " const receipts=audit.filter("
    require(s.count(before) == 1, "captured")
    module = """const {walkTo}=await load('doomvault_policy');
const {travel,order}=await load('court_route');
"""
    return (
        s.replace("const W='wizard'", module + "const W='wizard'")
        .replace("proposal:{assist:", "proposal:{load:q.load,assist:")
        .replace(
            before,
            " const atCall=actors();let transfer;\n {\n"
            + (HERE / "soul_pilot.js.inc").read_text()
            + " }\n"
            + before,
        )
        .replace("return {q,calls,", "return {q,transfer,calls,")
        .replace("at:r.at,actors:actors(),receipts", "at:r.at,actors:atCall,receipts")
    )


def loadout(level):
    w = sheet.kit("Wizard", level)
    c = sheet.kit("Cleric", level)
    pack = next(t for name, n, t in w["items"] if name == "Scholar's Pack" and n == 1)
    # The original validator actually gave the cleric a component pouch in
    # addition to the amulet. One pound reserves the bronze-chain key.
    pouch = next(t for name, n, t in w["items"] if name == "Component Pouch" and n == 1)
    weight = w["load100"] - pack + 100 + c["load100"] + pouch + 100 * sheet.MASS[1]
    require(
        w["normal100"] < weight <= 2 * w["normal100"]
        and weight + pack > 2 * w["normal100"],
        "check load",
    )
    return {
        "weight": weight,
        "pack": pack,
        "capacity": w["normal100"],
        "body": 100 * sheet.MASS[1],
        "equipment": c["load100"] + pouch,
        "key": 100,
    }


def request(q, style):
    require(style in STYLES, "unknown intervention")
    return q | {
        "variant": style,
        "load": loadout(q["level"]) | {"liftCounts": style == "lift"},
    }


def run(root, n, name="route", limit=None):
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rows = list(start.calls().values())[:limit]
    handoff_door.execute(
        root, n, code, driver(), name, [request(q, i) for q, _ in rows for i in STYLES]
    )


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        *(sys.argv[3:4]),
        limit=int(sys.argv[4]) if len(sys.argv) > 4 else None,
    )
