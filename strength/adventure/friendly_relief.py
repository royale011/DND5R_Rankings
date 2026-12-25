"""After another injury, either alert companion may watch two stable patients."""

import sys
from pathlib import Path

from . import friendly_healthy, rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "1982751ba4cb7e9c3bb3d2ba46606bf10aa5d314e5a0cdcad28e5c49522f2dbe"


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = friendly_healthy.build(root)
    require(path.name == PARENT, "different alert")
    f = opened(path)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "    const guard='warlock';\n    return patient==='cleric'&&at(guard)==='area32'",
                """    const guard=examined.get('rogue')?.get(patient)==='stable'?'rogue':'warlock';
    return ['cleric','warlock'].includes(patient)&&guard!==patient&&at(guard)==='area32'""",
            )
        ],
    )
    mark = "      if(options.splitWatch&&id==='wizard'&&where(p,id)==='area32'&&view().visible.held.includes(key)&&"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """      if(options.splitWatch&&id==='wizard'&&where(p,id)==='area32'&&view().visible.held.includes(key)&&
          here.length===2&&here.every(x=>['warlock','cleric'].includes(x.id)&&known(x.id)==='stable')&&
          view().visible.people.some(x=>x.id==='rogue'&&x.conscious)&&where(p,'rogue')==='area32'&&
          p.view('rogue').visible.held.length<2){
        for(const patient of ['cleric','warlock']){
          if(!select(p,'rogue','bind-wounds',{target:patient}))return 'unable to check both';
          if(!p.view('rogue').visible.assessed.some(([g,s])=>g===patient&&s==='stable'))return 'new injury';
        }
        options.check('rogue on watch');
        return 'dual';
      }
"""
                + mark,
            ),
            (
                "    if(stop==='share'){\n      watching=true;",
                """    if(stop==='share'||stop==='dual'){
      watching=stop==='dual'?'rogue':'warlock';""",
            ),
            (
                "    const off=()=>p.view('warlock');",
                "    const off=()=>p.view(watching);",
            ),
            (
                "      const result=p.lookout('warlock',options.quietClock);",
                "      const result=p.lookout(watching,options.quietClock);",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return friendly_healthy.driver()


def cases(inputs):
    for q in friendly_healthy.cases(inputs):
        if q["rule"] == "risk":
            yield q | {"extraWatch": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "relief", list(cases(rejoin.frozen()))
    )
