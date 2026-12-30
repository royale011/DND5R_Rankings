"""Return from the west door. Resolve the current rise once, not after each book."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_warned as parent
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "4a0881b7e967330d6aa5a2d6cb553d577b1cc70744de39b7be916e50ec4f6189"


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = parent.build(root)
    require(p.name == PARENT, "different cue")
    f = opened(p)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "const actionId=session.start(q);advance(",
                "const priorAlert=bookAlert,actionId=session.start(q);advance(",
            ),
            ("const alarm=reader&&bookAlert===0?", "const alarm=reader?"),
            (
                "if(d.adapterId==='read-quarter'&&bookAlert>0)",
                "if(d.adapterId==='read-quarter'&&bookAlert!==priorAlert)",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "    const stop=tend(p,id,options);",
                """    let stop=tend(p,id,options);
    if(stop==='watcher down'){
      const off=others.find(g=>p.view(g).own.state.hp>0&&where(p,g)==='area32'&&
        p.view(g).visible.people.some(e=>e.id===id&&!e.conscious)&&
        !p.view(g).visible.enemies.some(e=>!e.down||e.unstable));
      if(!off)return stop;
      options.check('second watcher');
      const status=tend(p,off,{...options,watchRest:false});
      if(status)return status;
      if(!p.view(id).own.state.hp)return 'cannot resume';
      if(p.view(off).visible.held.includes(key)&&!select(p,off,'give',{target:id,item:key}))return 'hand-back pending';
      if(!p.view(id).visible.held.includes(key))return 'no key';
      stop=null;
    }""",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return parent.driver()


def cases(records):
    for q in parent.cases(records):
        yield q | {"resumed": True}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "resumed", list(cases(rejoin.frozen()))
    )
