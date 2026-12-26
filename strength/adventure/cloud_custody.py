"""The traveller keeping the departure field inactive crosses last."""

import json
import sys
from pathlib import Path

from . import cloud_return as back
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "cefc22a007a4709fb17117515cf0bda68fe1a738f5823baa16db9668f7e6049b"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = back.build(root)
    require(p.name == PARENT, "different transfer")
    f = opened(p)
    change(
        f,
        back.POLICY,
        [
            (
                "  for(const id of living){\n    p.turn(id,v=>{",
                """  const ordered=[...living.filter(i=>i!==leader),leader];
  if(!living.includes(leader)||ordered.length!==living.length)throw Error('lost key');
  for(const id of ordered){
    p.turn(id,v=>{""",
            ),
            (
                "  if(!crew.every(i=>where(p,i)==='area32'&&p.view(i).own.state.hp))return 'unready group';",
                """  for(let i=0;i<3&&!crew.every(k=>p.view(k).own.state.hp);i++){
    if(view().visible.enemies.some(t=>!t.down))return 'unsafe to wait';
    const here=view().visible;
    const need=crew.filter(k=>!p.view(k).own.state.hp);
    if(!need.every(k=>where(p,k)==='area32'&&observed(k)==='stable'&&
      here.people.some(e=>e.id===k&&e.prone&&!e.conscious)))return 'unassessed';
    options.check('at bedside '+i);
    const status=p.lookout(leader,false);
    if(status!=='update')return 'wait '+status;
    for(const k of need)if(p.view(k).own.state.hp&&p.view(k).visible.prone)select(p,k,'stand');
  }
  if(!crew.every(i=>where(p,i)==='area32'&&p.view(i).own.state.hp))return 'unready group';""",
            ),
        ],
    )
    return seal(root / "vault", f)


def needed(r):
    return r["stop"] == "unready group" or (
        any(h["stage"] == "gate after call" for h in r["branch"])
        and r["stop"] == "outpost"
        and any(not e["dead"] and e["at"] == "g31-rim" for e in r["final"])
    )


def cases(root, inputs):
    for q in back.cases(root, inputs):
        if needed(json.loads((root / "survive" / (digest(q) + ".json")).read_bytes())):
            yield q | {"last": True}


def driver():
    return back.driver()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    b = build(folder)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        folder,
        int(sys.argv[2]),
        b,
        driver(),
        "custody",
        list(cases(folder, rejoin.frozen())),
    )
