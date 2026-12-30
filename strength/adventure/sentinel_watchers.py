"""Let an able witness stay at the bed while a companion asks the next witness."""

import sys
from pathlib import Path

from . import rejoin, sentinel_channel
from . import sentinel_rules as parent
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "acb207ebd0992a86ee8a45436e9c91583bdf6f9c6a84cf777d92631fa0eab10f"


def build(root):
    p = parent.build(root)
    require(p.name == PARENT, "changed counterfactual")
    f = opened(p)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "  const quiet=id=>able(id)&&roomOf(id)&&!full.view(id).enemies.some(g=>!g.down)&&\n    pcIds.every(i=>able(i));",
                """  function guarded(patient){
    const guard='warlock';
    return patient==='cleric'&&at(guard)==='area32'&&at(patient)===at(guard)&&able(guard)&&!resting(guard)&&
      examined.get(guard)?.get(patient)==='stable'&&allyState(patient)==='stable'&&
      full.visible(guard,patient)&&!full.view(guard).enemies.some(g=>!g.down||g.unstable);
  }
  const quiet=id=>able(id)&&roomOf(id)&&!full.view(id).enemies.some(g=>!g.down)&&
    pcIds.every(i=>able(i)||guarded(i));""",
            )
        ],
    )
    mark = "    if(here.some(x=>known(x.id)==='stable')){"
    depart = "  if(!march(p,['area31','g31-rim'],party.filter"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                mark
                + """
      if(options.splitWatch&&id==='wizard'&&where(p,id)==='area32'&&view().visible.held.includes(key)&&
          here.length===1&&here[0].id==='cleric'&&
          ['rogue','warlock'].every(g=>view().visible.people.some(h=>h.id===g&&h.conscious)&&where(p,g)==='area32')&&
          p.view('warlock').visible.held.length<2){
        if(!select(p,'warlock','bind-wounds',{target:'cleric'}))return 'no examination';
        if(p.view('warlock').visible.assessed.some(([g,s])=>g==='cleric'&&s==='stable')){
          options.check('two watchers');
          return 'share';
        }
      }""",
            ),
            (
                "  const told=heard(p.view(face),'phaia');",
                "  let watching=false;\n  const told=heard(p.view(face),'phaia');",
            ),
            (
                "    let stop=tend(p,id,options);",
                "    let stop=tend(p,id,{...options,splitWatch:!told});",
            ),
            (
                "    if(stop){\n      if(stop!=='requested'",
                """    if(stop==='share'){
      watching=true;
      if(!walkTo(p,id,'area31'))return 'separated';
      const here=p.view(id).visible;
      if(!here.laboratoryCeasefire||here.enemies.some(e=>!e.down))return 'unsafe laboratory';
      if(!here.people.some(e=>e.id==='kelson'&&e.conscious)){
        if(!here.people.some(e=>e.id==='kelson'&&!e.conscious))return 'missing witness';
        const result=p.lookout(id,options.quietClock);
        if(result!=='update')return result;
      }
      options.check('witness awake');
    }else if(stop){
      if(stop!=='requested'""",
            ),
            (
                depart,
                """  if(watching){
    // Return to check, without learning the patient's future wake time.
    if(!walkTo(p,'wizard','area32'))return 'cannot check ward';
    options.check('reader returns');
    const off=()=>p.view('warlock');
    if(!off().own.state.hp||off().visible.enemies.some(x=>!x.down))return 'no safe vigil';
    if(off().visible.people.some(e=>e.id==='cleric'&&!e.conscious)){
      if(!off().visible.assessed.some(([g,s])=>g==='cleric'&&s==='stable'))return 'reassess';
      const result=p.lookout('warlock',options.quietClock);
      if(result!=='update')return result;
    }
    if(!off().visible.people.some(e=>e.id==='cleric'&&e.conscious))return 'still waiting';
    regroup(p);
    if(!march(p,['area32','area31']))return 'not regrouped';
    options.check('ward reunited');
  }
"""
                + depart,
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return parent.driver()


def cases(inputs):
    for q in sentinel_channel.cases(inputs):
        if q["proxy"] == "guard":
            yield q | {"proxy": "expend"}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "watchers", list(cases(rejoin.frozen()))
    )
