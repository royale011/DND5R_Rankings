"""Continue with an actual surviving holder. No assumed rescue or borrowed class features."""

import sys
from pathlib import Path

from . import rejoin, sentinel_channel
from . import sentinel_blade as base
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "c5b2a1e95fe011bf3d1ed5e74bbbc3961c4ae0b19ef736fe63e8c92a4b22dba9"


def build(root):
    prev = base.build(root)
    require(prev.name == PARENT, "wrong blade")
    f = opened(prev)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "    pcIds.every(i=>able(i));",
                """    pcIds.every(i=>able(i)||body(i).dead&&examined.get(id)?.get(i)==='dead');""",
            )
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "visibleTargets(id).filter(g=>incoming.includes(g)&&able(g)&&dist(id,g)<=5):[];",
                "visibleTargets(id).filter(g=>(incoming.includes(g)||column.includes(g))&&able(g)&&dist(id,g)<=5):[];",
            ),
            (
                "drawSword:id==='rogue'&&ready(id)&&incoming.some",
                "drawSword:id==='rogue'&&ready(id)&&(visit&&area(id)==='33'&&column.some(g=>able(g)&&visible(id,g)&&dist(id,g)<=5)||incoming.some",
            ),
            ("!visible(id,g)||dist(id,g)<=5)),", "!visible(id,g)||dist(id,g)<=5))),"),
        ],
    )
    name = "doomvault_approach_policy.mjs"
    src = f[name].decode()
    at = src.index("  if(!select(p,'wizard','interview',{target:'kelson'})")
    tail = src.index("const disabled=", at)
    search = src[at:tail].replace("'wizard'", "leader").replace('"wizard"', "leader")
    start = src.index("export function returnToOutpost(p){")
    end = src.index("export function playApproach(", start)
    travel = (
        src[start:end]
        .replace("returnToOutpost(p)", "returnToOutpost(p,leader='wizard')")
        .replace("deliverRoute(p)", "deliverRoute(p,leader='wizard')")
    )
    travel = (
        travel.replace("newConnection(p,'wizard',", "newConnection(p,leader,")
        .replace('p.view("wizard")', "p.view(leader)")
        .replace("p.view('wizard')", "p.view(leader)")
        .replace("moved(p,'wizard',", "moved(p,leader,")
        .replace("select(p,'wizard',", "select(p,leader,")
    )
    extension = """
export function survivor(p,options){
  const leader='rogue',view=()=>p.view(leader);
  // This route starts at the stone. Only deaths the survivor actually
  // examined can explain leaving party members out of the marching order.
  if(where(p,leader)!=='stone32'||!view().own.state.hp||!view().visible.held.includes(key))return 'no new bearer';
  if(!['warlock','wizard'].every(k=>view().visible.assessed.some(([i,s])=>i===k&&s==='dead')))return 'unknown status';
  if(!walkTo(p,leader,'area32'))return 'cannot collect survivors';
  const crew=['cleric',leader];
  if(!view().visible.people.some(e=>e.id==='cleric'&&e.conscious))return 'patient down';
  const medic=()=>p.view('cleric');
  if(medic().visible.prone)select(p,'cleric','stand');
  if(!march(p,['area32','area31'],crew))return 'cannot reach witness';
  if(!view().visible.laboratoryCeasefire||view().visible.enemies.some(z=>!z.down))return 'unsafe witness';
  const awake=()=>view().visible.people.some(z=>z.id==='kelson'&&z.conscious);
  if(!awake()){
    if(!view().visible.people.some(z=>z.id==='kelson'&&!z.conscious))return 'absent witness';
    if(!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'}))){
      const status=p.lookout(leader,false);
      if(status!=='update')return status;
    }
  }
  if(!awake())return 'witness down';
  options.check('new speaker');
  const told=false,lastCourtHostile=false;
"""
    f[name] = (src[:start] + travel + src[end:] + extension + search).encode()
    return seal(root / "vault", f)


def driver():
    script = base.driver()
    a = script.index(" const phases=[];")
    b = script.index(" // If recovery", a)
    # The original full pilot remains responsible for every prior choice.
    script = (
        script[:a]
        + """ const phases=[];
 const left=stop,leader='rogue';
 if(stop==='requested'){
   stop=survivor(p,{check,clockwise:q.seed%2===0});
   if(!stop){
     check('new reader');
     if(q.higher)rescue='higher';
     if(!gateWork(p,'g31',q.kind,phases,leader))stop='first rim';
     else if(!returnToOutpost(p,leader))stop='outpost';
     else if(!gateWork(p,'g33',q.kind,phases,leader))stop='second rim';
     else stop=deliverRoute(p,leader);
   }
 }
"""
        + script[b:]
    )
    return (
        script.replace("const {fallenWindow,", "const {survivor,fallenWindow,")
        .replace(
            "function gateWork(p,name,kind,record){",
            "function gateWork(p,name,kind,record,W){",
        )
        .replace(" return {q,approachMoves,", " return {q,left,approachMoves,")
    )


def cases(inputs):
    for q in base.cases(inputs):
        for higher in (False, True):
            yield q | {"higher": higher}
    for q in sentinel_channel.cases(inputs):
        if q["proxy"] == "observe" and q["retry"] == 41:
            for higher in (False, True):
                yield q | {"close": False, "higher": higher}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "relay", list(cases(rejoin.frozen()))
    )
