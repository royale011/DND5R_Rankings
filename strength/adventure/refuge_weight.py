"""Place the same patient using the optional speed and load limits. No item is silently discarded."""

import sys
from pathlib import Path

from . import burden_sheets, rejoin
from . import refuge_trial as camp
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "0081136f5a16f9364bcf209b535e6af19349145d95ee2f4dd212f06ad1dadbca"


def loadout(pounds=145):
    profiles = [burden_sheets.kit(c, 9) for c in ("Wizard", "Cleric", "Warlock")]
    a, b, c = profiles
    pack = next(row[2] for row in a["items"] if row[0] == "Scholar's Pack")
    total = a["load100"] + b["load100"] + 100 * pounds
    require(c["load100"] + pack <= c["normal100"], "handover overload")
    return {
        "profiles": profiles,
        "body": pounds,
        "full": total,
        "pack": pack,
        "light": total - pack,
        "capacity": a["normal100"],
        "drag": 2 * a["normal100"],
    }


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = camp.build(root)
    require(b.name == PARENT, "ward changed")
    f = opened(b)
    amounts = loadout()
    f["carry.json"] = encode(amounts)
    change(
        f,
        camp.DAY,
        [
            (
                "  const npc=new Map();",
                """  initialItems.push({id:'scholar-load',holder:'wizard',kind:'item'});
  const npc=new Map();""",
            ),
            (
                "    return [{target:patient}];",
                """    const load=JSON.parse(read('carry.json'));
    const handed=onPerson('scholar-load','warlock');
    if((handed?load.light:load.full)>load.drag)return [];
    return [{target:patient}];""",
            ),
            (
                "    cost:1,save:'unconscious'",
                "    pack:position('scholar-load').holder,cost:1,save:'unconscious'",
            ),
        ],
    )
    change(
        f,
        camp.POLICY,
        [
            (
                "  if(!safeLab(watch())||!walkTo(p,w,'area32')",
                """  const pack='scholar-load';
  if(options.shiftPack){
    if(!safeLab(watch())||!select(p,w,'draw',{item:pack})||
        !select(p,w,'give',{target:attendant,item:pack}))return 'cannot transfer pack';
  }
  if(!safeLab(watch())||!walkTo(p,w,'area32')""",
            ),
            (
                "  if(!select(p,attendant,'bind-wounds'",
                """  if(options.shiftPack){
    if(!select(p,attendant,'give',{target:w,item:pack})||!select(p,w,'stow',{item:pack}))return 'equipment left behind';
  }
  if(!select(p,attendant,'bind-wounds'""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        camp.driver()
        .replace(
            "const settings={refuge:", "const settings={shiftPack:q.shiftPack,refuge:"
        )
        .replace(
            "const stored={ward,payments,",
            """const kit=audit.filter(e=>e.type==='completion'&&e.declaration?.item==='scholar-load')
   .map(e=>[e.at,e.actorId,e.adapterId,e.declaration?.target??null,e.channel]);
 const stored={ward,payments,kit,pack:day.referee.position('scholar-load'),""",
        )
    )


def cases(inputs):
    for q in camp.cases(inputs):
        if q["refuge"] == "lab" and q["retry"] in (2, 6, 26, 28):
            for shift in (False, True):
                yield q | {"refuge": "heavy", "shiftPack": shift}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), b, driver(), "burden", list(cases(rejoin.frozen()))
    )
