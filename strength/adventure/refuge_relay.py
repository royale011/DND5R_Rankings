"""Do not end a renewed battle on the first casualty while another PC is still acting."""

import json
import sys
from pathlib import Path

from . import refuge_flight as flight
from . import refuge_trial as camp
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "ffae0a32e54f658c4c50f1feec4e5f8d51590e8b2f1ef87168ea4f9dc6cb6828"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = flight.build(root)
    require(p.name == PARENT, "new opponent")
    f = opened(p)
    change(
        f,
        camp.POLICY,
        [
            (
                """    for(let i=0;i<12&&danger(me())&&up(p,id);i++){
      for(const who of team)if(up(p,who))p.turn(who,v=>respond(who,v,s=>s.visible.enemies.filter(t=>!t.down)));
      if(danger(me())&&up(p,id))p.waitRound();
    }
    if(!team.some(i=>up(p,i)))p.lastChance();
    if(team.some(i=>!up(p,i)||danger(p.view(i))))return 'new engagement';""",
                """    const live=()=>team.filter(i=>up(p,i));
    const engaged=()=>live().some(i=>danger(p.view(i)));
    for(let i=0;i<12;i++){
      if(!live().length)p.lastChance();
      if(!engaged())break;
      for(const who of team){
        if(up(p,who))p.turn(who,v=>respond(who,v,s=>s.visible.enemies.filter(t=>!t.down)));
      }
      if(engaged())p.waitRound();
    }
    if(!live().length||engaged())return 'guards unresolved';
    if(!up(p,id)&&up(p,'rogue')){
      const friend='rogue',v=()=>p.view(friend);
      if(!sees(v(),id)||!sees(v(),id).prone)return 'missing patient';
      if(v().visible.held.includes('shortbow'))select(p,friend,'stow',{item:'shortbow'});
      for(let n=0;n<3&&!up(p,id);n++){
        if(!select(p,friend,'bind-wounds',{target:id}))break;
        if(assessed(v(),id)!=='dying')break;
      }
      if(!up(p,id)&&assessed(v(),id)==='stable'){
        options.check('reverse vigil');
        const result=p.lookout(friend,false);
        if(result!=='update')return 'renewed alert';
      }
      if(!up(p,id))return 'ward unready';
      if(me().visible.prone)select(p,id,'stand');
      if(!select(p,id,'take',{item:key}))return 'cannot recover again';
      options.check('reverse rescue');
    }
    if(team.some(i=>!up(p,i)))return 'casualty at second contact';
    if(!me().visible.held.includes(key)&&!select(p,id,'take',{item:key}))return 'seal absent after second contact';""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return flight.driver()


def cases(root, inputs):
    for q in flight.cases(root, inputs):
        v = json.loads((root / "retreat" / (digest(q) + ".json")).read_bytes())
        if v["stop"] == "new engagement":
            yield q | {"relay": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        b,
        driver(),
        "return-aid",
        list(cases(root, rejoin.frozen())),
    )
