"""2E. Separate prior knowledge, a warning at the barracks, and a paid discovery."""

import sys
from pathlib import Path

from . import horizon_exile as prior
from . import horizon_tail as frozen
from . import rejoin, roving
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = frozen.PARENT
MAIN = "local"
PLANS = ("briefed", "warned", "discovered")
HERE = Path(__file__).parent


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "prior")
    f = opened(p)
    apply(f)
    return seal(root / "vault", f)


def apply(f):
    f["notice.json"] = encode(read(roving.BOOK, roving.ZONE + "/5/entries/4/entries/3"))
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "  let sent=null,attempted=false;",
                """  let sent=null,attempted=false;
  let knownBarrier=null;
  function grantNotice(id,source){
    if(id!=='cleric'||knownBarrier)return;
    knownBarrier={actor:id,source,when:clock(),point:at(id)};
    note('barrier-notice',knownBarrier);
  }""",
            ),
            (
                "  function arrived(id){",
                """  function arrived(id){
    if(area(id)==='35'&&opt.notice==='warned')grantNotice(id,'at-barracks');""",
            ),
            (
                "    if(id!==minder||!opt.exile",
                "    if(knownBarrier||id!==minder||!opt.exile",
            ),
            (
                "        attempted=true;",
                """        attempted=true;
        if(payload.sealed)grantNotice(minder,'spell-denied');""",
            ),
            (
                "  function view(id){return {",
                """  function view(id){return {
    knowsBarrier:id==='cleric'&&!!knownBarrier,""",
            ),
            ("  const thisApproach={keys,", "  const thisApproach={grantNotice,keys,"),
        ],
    )
    change(
        f,
        "doomvault.mjs",
        [
            (
                "      if(d.event==='entry-permission'){",
                """      if(d.event==='entry-permission'){
        if(proposal.notice==='briefed')full.grantNotice('cleric','briefing');""",
            ),
            (
                "  const gathered=()=>pcIds.every(i=>able(i)&&at(i)==='gatehouse');",
                """  const gathered=()=>clock()<=12?pcIds.every(i=>able(i)&&at(i)==='gatehouse'):
       full.view('cleric').knowsBarrier&&area('cleric')==='35'&&
       ['wizard','cleric','warlock'].every(i=>able(i)&&at(i)===at('cleric'));""",
            ),
            ("||!gathered()||clock()>12)return [];", "||!gathered())return [];"),
            (
                "flatMap(q=>formations.map(targets=>",
                "flatMap(q=>formations.filter(ts=>clock()<=12||!ts.includes('rogue')).map(targets=>",
            ),
            (
                "      notes('early-aid',{...payload,actor:ctx.actorId,covered});",
                """      notes('early-aid',{...payload,actor:ctx.actorId,covered,point:at(ctx.actorId),
          places:targets.map(i=>at(i)),known:full.view(ctx.actorId).knowsBarrier});""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "        const control=a.find(is('cast-banishment'));",
                """        if(v.visible.knowsBarrier&&seen.length){
          const protection=a.find(z=>z.adapterId==='cast-aid'&&z.rank===4&&!z.targets.includes('rogue'));
          if(protection)return protection;
        }
        const control=a.find(is('cast-banishment'));""",
            ),
            (
                "  if(options.boost&&!chooseOne",
                """  if(p.view('cleric').visible.knowsBarrier)options.boost=4;
  if(options.boost&&!chooseOne""",
            ),
        ],
    )


def driver():
    return (
        prior.driver()
        .replace("proposal:{exile:", "proposal:{notice:q.notice,exile:")
        .replace(
            " return {q,banish,",
            """ const news=r.history.filter(e=>e.kind==='barrier-notice');
 return {q,news,banish,""",
        )
    )


def cases(records):
    for mode in PLANS:
        for q in prior.cases(records, ["blocked"]):
            yield q | {"notice": mode, "omit": "rogue", "arm": mode}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "notice", list(cases(rejoin.frozen()))
    )
