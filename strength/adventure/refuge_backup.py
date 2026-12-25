"""Keep the other original members eligible even in the no-healing control."""

import json
import sys
from pathlib import Path

from . import cloud_passage as passage
from . import refuge_resources as resources
from . import refuge_trial as camp
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .validation import digest

PARENT = "3c0229c3ba83e0750a87c3548ef0d599294c7fd07e94e6d11395f8dad83b6edc"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = resources.build(root)
    require(p.name == PARENT, "different controls")
    f = opened(p)
    h = opened(passage.build(root))
    # The unchanged community reader and the actual scout movement from
    # the previous two-way gate experiment. Never grant transit on possession.
    for name, lo, hi in (
        (camp.POLICY, "export function deliverRoute(", "export function playApproach("),
        (camp.ROOM, "  function crossed(id,route){", "  const received="),
    ):
        s = h[name].decode()
        text = f[name].decode()
        a = text.index(lo)
        f[name] = (
            text[:a]
            + s[s.index(lo) : s.index(hi, s.index(lo))]
            + text[text.index(hi, a) :]
        ).encode()
    return seal(root / "vault", f)


def driver():
    s = resources.driver()
    change_at = " // If recovery didn't occur immediately,"
    require(s.count(change_at) == 1, "different emergency")
    s = s.replace(
        change_at,
        """
 const lastOriginal=[];
 if(stop==='second rim'&&settings.finishedBy==='wizard'){
   const consult=id=>p.view(id);
   for(const id of [A,'rogue']){
     const a=consult(id);
     if(!a.own.state.hp||a.visible.at!=='g33-rim'||!a.visible.people.some(t=>t.id===W&&t.prone&&!t.conscious)||
        a.visible.enemies.some(g=>!g.down))continue;
     if(a.visible.held.includes('shortbow'))select(p,id,'stow',{item:'shortbow'});
     for(let j=0;j<3;j++){
       const state=consult(id).visible.assessed.find(e=>e[0]===W)?.[1];
       if(state&&state!=='dying')break;
       if(!select(p,id,'bind-wounds',{target:W}))break;
     }
     const observed=consult(id).visible.assessed.find(e=>e[0]===W)?.[1];
     if(!['dead','stable'].includes(observed)||!select(p,id,'take',{item:key})||!carries(consult(id),key))continue;
     lastOriginal.push({who:id,observed,status:role(consult(id),'g33')});
     stop=deliverRoute(p,id);
     break;
   }
 }
"""
        + change_at,
    )
    return s.replace(
        " return {q,stored,",
        """ const effective=r.history.filter(e=>e.kind==='last-cross');
 return {q,lastOriginal,effective,stored,""",
    )


def applies(v):
    return v["q"]["variant"] == "no-healing" and v["stop"] == "second rim"


def cases(root, inputs):
    for q in resources.cases(root, inputs):
        if applies(
            json.loads((root / "resources" / (digest(q) + ".json")).read_bytes())
        ):
            yield q | {"lateHandoff": True}


if __name__ == "__main__":
    p = Path(sys.argv[1])
    b = build(p)
    print(b.name, digest(driver()), flush=True)
    rejoin.execute(
        p, int(sys.argv[2]), b, driver(), "handover", list(cases(p, rejoin.frozen()))
    )
