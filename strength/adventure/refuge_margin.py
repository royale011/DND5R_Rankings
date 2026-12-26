"""Use the same quarter-HP post-combat caution at the second rim as at the first."""

import sys
from pathlib import Path

from . import refuge_relay as relay
from . import refuge_trial as camp
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "9bcc9e7d77a00c2f4c72a027acfbe80bc9e5abd9ef25401c54e68966e1ffc89d"


def build(root):
    b = root / "vault" / PARENT
    if not b.exists():
        b = relay.build(root)
    require(b.name == PARENT, "wrong pressure")
    f = opened(b)
    change(
        f,
        camp.DAY,
        [
            (
                "at(o.actorId)==='g31-rim'||at(o.actorId)==='area31'&&parts",
                "['g31-rim','g33-rim'].includes(at(o.actorId))||at(o.actorId)==='area31'&&parts",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = relay.driver()
    marker = " const beforeKey=p.view(W);"
    require(s.count(marker) == 1, "no second gate")
    return s.replace(
        marker,
        """ if(W===C&&name==='g33'){
   const state=p.view(C);
   if(state.visible.at==='g33-rim'&&state.own.state.hp>0&&state.own.state.hp*4<=state.own.state.maxHp&&
     !state.visible.enemies.some(e=>!e.down)){
     let used=false;
     p.turn(C,v=>{
       if(used)return;
       const available=v.attempts.filter(x=>x.adapterId==='cast-cure-wounds'&&x.route==='slot'&&x.target===C);
       const cast=available.sort((a,b)=>a.rank-b.rank)[0];
       used=!!cast;return cast;
     });
   }
 }
"""
        + marker,
    )


def applies(v):
    return any(
        z["id"] == "cleric"
        and z["name"] == "g33"
        and z["attempts"]
        and 0 < z["attempts"][0][1] * 4 <= 66
        for z in v["phases"]
    )


def cases(root):
    import json

    for folder in ("again", "retreat", "return-aid"):
        for f in sorted((root / folder).glob("*.json")):
            v = json.loads(f.read_bytes())
            if applies(v):
                yield v["q"] | {"internal": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    b = build(root)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(root, int(sys.argv[2]), b, driver(), "margin", list(cases(root)))
