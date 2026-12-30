"""A second trip after delivery. Same encounter window, two different rest opportunities."""

import sys
from pathlib import Path

from . import horizon_exile as prior
from . import horizon_ward as ward
from . import rejoin
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "49ed42b1c9fb0eb91627d905fff7b32e4e34cb07cece5aab3a0202bc28aa58ba"
HERE = Path(__file__).parent
PLANS = ("keep", "late", "aid4", "ward-key", "ward-medic", "banish-local")
WINDOWS = ("duty", "rest")


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "changed initial pressure")
    f = opened(p)
    mark = "  const world=mutation('doomvault-world'"
    change(
        f,
        "doomvault.mjs",
        [
            (
                "const gathered=()=>pcIds.every(i=>able(i)&&at(i)==='gatehouse');",
                """const reassigned=()=>!!full?.received()&&pcIds.every(i=>able(i)&&at(i)==='area33'&&
      !full.view(i).enemies.some(t=>!t.down||t.unstable));
  const gathered=()=>clock()<=12?pcIds.every(i=>able(i)&&at(i)==='gatehouse'):reassigned();""",
            ),
            (
                "||!gathered()||clock()>12)return",
                "||!gathered()||clock()>12&&!proposal.delay)return",
            ),
            (
                mark,
                """  adapters.push(mutation('carry-stores',REF,{
    propose:o=>!turnLease&&pcIds.includes(o.actorId)&&canAct(o.actorId)&&
         reassigned()&&clock()+3600<horizon?[{}]:[],
    precheck(o){need(this.propose(o).length,'unavailable duty');
      return {channel:'exclusive',duration:3600,occupancy:3600,payment:null,onInterrupt:true};},
    begin:()=>yes(),resolve:()=>yes(),interrupt:()=>yes(),apply:()=>{}
  }));
"""
                + mark,
            ),
        ],
    )
    f["doomvault_approach_policy.mjs"] += (
        b"\n" + (HERE / "horizon_tail.js.inc").read_bytes()
    )
    return seal(root / "vault", f)


def driver():
    s = (
        prior.driver()
        .replace(
            "fallenWindow,reachLaboratory,", "secondOrder,fallenWindow,reachLaboratory,"
        )
        .replace("proposal:{exile:", "proposal:{delay:q.delay,exile:")
    )
    return s.replace(" return {q,banish,", """ const initial={q,banish,""").replace(
        "rankEligible:false};",
        """rankEligible:false};
 const transition={at:r.at,actors:initial.actors,final,halted:r.nodes,passed:!!moved,proof:moved??null,
    key:active.position,alert:r.alerts,stop,stock,watch,banish,wards,wardHits,rolls,spells,turns};
 const extension=secondOrder(day,p,q);
 return {transition,extension,q,rankEligible:false};
""",
    )


def cases(records):
    for window in WINDOWS:
        for mode in PLANS:
            name = "keep" if mode in ("late", "banish-local") else mode
            for q in ward.cases(records, [name]):
                if q["seed"] % 8:
                    continue
                yield q | {
                    "window": window,
                    "arm": mode,
                    "delay": mode == "late",
                    "exile": "local" if mode == "banish-local" else None,
                }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen()))
    if len(sys.argv) == 4:
        jobs = jobs[: int(sys.argv[3])]
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "deeper", jobs)
