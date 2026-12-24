"""An additional way to secure a rest. The observed red wizard must actually be reachable."""

import sys
from pathlib import Path

from . import horizon_shelter as base
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "ed6d807f9410586b3c96a377fa2c29be3c9bd4e799c561c0315d5f1f27109d75"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "return changed")
    f = opened(p)
    mark = "  function afterHit(h){"
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                mark,
                """  const redWitnesses=new Set();
  function afterHit(h){
    if(h.id==='evoker'&&body(h.id).dead&&at(h.id)==='mouth0'){
      for(const who of pcIds)if(able(who)&&visible(who,h.id))redWitnesses.add(who);
      note('red-seen',{where:at(h.id),by:[...redWitnesses]});
    }""",
            ),
            (
                "  function view(id){return {",
                "  function view(id){return {redAtDoor:redWitnesses.has(id),",
            ),
            (
                "    installExile(adapters,mutation,yes);",
                """    installExile(adapters,mutation,yes);
    ordinary('inspect-red',ref('area32'),o=>redWitnesses.has(o.actorId)&&at(o.actorId)==='mouth0'&&
      at('evoker')==='mouth0'&&body('evoker').dead&&ready(o.actorId)?[{}]:[],()=>yes(),ctx=>{
        note('red-examined',{by:ctx.actorId,atDoor:at(ctx.actorId)});
      });""",
            ),
        ],
    )
    a = "  keepSpare(p);"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                a,
                a
                + """
  const alert=v=>v.visible.enemies.some(e=>!e.down||e.unstable);
  const walker=['warlock','cleric','rogue'].find(id=>{
    const v=p.view(id);
    return v.own.state.hp&&v.visible.redAtDoor&&v.visible.at==='area32'&&
     !v.visible.ownKeys.length&&!alert(v)&&v.visible.held.length<2;
  });
  if(walker&&party.every(id=>where(p,id)==='area32'&&p.view(id).own.state.hp>0&&!alert(p.view(id)))){
    const path=['area32','near32','post32','cell32b','mouth0'];
    if(!march(p,path,[walker]))return 'no approach to door';
    if(alert(p.view(walker)))return 'search interrupted';
    if(select(p,walker,'inspect-red')&&p.view(walker).visible.localKeys.includes('key-court')){
      if(select(p,walker,'take',{item:'key-court'}))select(p,walker,'stow',{item:'key-court'});
    }
    if(!march(p,[...path].reverse(),[walker]))return 'no return from door';
  }""",
            ),
            (
                "    if(!safe())return;\n    const seen=p.view(person).visible.localKeys;",
                """    if(!safe())return;
    if(p.view(person).visible.ownKeys.length)
      person=crew.find(id=>!p.view(id).visible.ownKeys.length);
    if(!person)return;
    const seen=p.view(person).visible.localKeys;""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return base.driver().replace(
        "const initial={q,banish,",
        """const red=r.history.filter(x=>x.kind==='red-seen'||x.kind==='red-examined');
 const initial={q,red,banish,""",
    )


def cases(records):
    for q in base.cases(records):
        yield q | {"courtKey": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "courier", list(cases(rejoin.frozen()))
    )
