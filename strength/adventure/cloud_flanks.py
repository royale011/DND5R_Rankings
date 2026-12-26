"""Compare immediate care and short flanking moves after a paid Dispel Magic."""

import json
import sys
from pathlib import Path

from . import cloud_trial as trial
from . import rejoin
from .chain_catalog import require
from .cloud_return import PARENT
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = trial.build(root)
    require(b.name == PARENT, "wrong basis")
    f = opened(b)
    name = "doomvault_approach.mjs"
    change(
        f,
        name,
        [
            (
                "response:opt.answer,active:!!mist",
                "response:opt.answer,active:!!mist,firstAid:formation.cleared===clock()&&opt.helpNow",
            ),
            (
                "    const dir=mist&&inside(coords(id))?1:",
                """    const out=formation.cleared===clock()&&opt.spread&&incoming.some(able)&&
      ['wizard','rogue'].includes(id)&&index<2;
    const dir=out?1:mist&&inside(coords(id))?1:""",
            ),
            (
                "      w.payStep(d.id,d.feet);\n      formation.places.set(d.id,d.to);",
                """      if(d.dir>0&&!mist){
        if(formation.cleared!==clock()||!opt.spread)throw Error('no split');
        const threats=incoming.filter(g=>able(g)&&dist(g,d.id)<=5&&visible(g,d.id));
        if(threats.some(g=>rule.distance(coords(g),d.to)>5))throw Error('provoked');
        note('fog-flank',{id:d.id,threats,from:d.from,to:d.to});
      }
      w.payStep(d.id,d.feet);
      formation.places.set(d.id,d.to);""",
            ),
            (
                "apply(ctx,{payload}){note('fog-clear',payload);mist=null;}",
                """apply(ctx,{payload}){
        note('fog-clear',payload);mist=null;formation.cleared=clock();
        if(opt.spread){
          tracks.wizard=[[-5,-5],[-10,-5]];
          tracks.rogue=[[-5,5],[-10,5]];
        }
      }""",
            ),
            (
                "const pick=clean??(opt.rule==='risk'?mixed:null);",
                "const pick=clean??(opt.rule==='risk'||(formation?.cleared&&opt.sacrifice)?mixed:null);",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "    if(!f.active&&!seen(v).length&&f.away)",
                """    if(f.firstAid&&id==='warlock'&&v.visible.people.some(g=>g.id==='cleric'&&g.prone&&!g.conscious)){
      const aid=v.attempts.find(is('bind-wounds',{target:'cleric'}));
      if(aid)return aid;
    }
    if(!f.active&&get('court-step'))return get('court-step');
    if(!f.active&&!seen(v).length&&f.away)""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return trial.driver().replace(
        "proposal:{origin:q.origin",
        "proposal:{spread:q.spread,sacrifice:q.sacrifice,helpNow:q.helpNow,origin:q.origin",
    )


def cases(root, inputs):
    for q in trial.cases(inputs):
        if q["feature"] != "plain" or q["origin"] != "middle":
            continue
        q = q | {"answer": "dispel"}
        path = root / "cloud" / (digest(q) + ".json")
        if not path.exists():
            continue
        x = json.loads(path.read_bytes())
        if not any(e.get("reason") == "dispel" for e in x["fog"]):
            continue
        for spread, help_now, sacrifice in (
            (False, True, False),
            (True, False, False),
            (True, True, False),
            (True, False, True),
            (True, True, True),
        ):
            yield q | {"spread": spread, "helpNow": help_now, "sacrifice": sacrifice}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rows = list(cases(root, rejoin.frozen()))
    require(len(rows) == 40, "unverified choices")
    rejoin.execute(root, int(sys.argv[2]), p, driver(), "flanks", rows)
