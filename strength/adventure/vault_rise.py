"""The first actual rise in the main 2E sample. Retain the real pending clock."""

import sys
from pathlib import Path

from . import rejoin, roving
from . import roving_alert as draw
from . import vault_shield as base
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "4ad73e4a8d74561ea4d304d335e6c0c9488c6e6004c115d022dee81bd34d8e51"


def picket(q):
    level, seed = q["level"], q["seed"]
    x = draw.Occasion("party", "alert-1", 14412, "hall", "hall", 0, 1, False)
    y = draw.Occasion("party", "g31-g33", 14412, "hall", "post", 1, 1, True)
    group = draw.draw(x, level, seed)
    other = draw.draw(y, level, seed)

    def d(n, m=4):
        return (
            1
            + int(digest(["2E/roam/v1", level, seed, "party", "alert-1", 1, n])[:8], 16)
            % m
        )

    require(
        group["kind"] == "thayan"
        and d(2) + d(3) >= 7
        and other["detail"] == q["detail"]["kind"] == "Wight",
        "different encounter",
    )
    names = ["Wight"] + ["Dread Warrior"] * d(4)
    people = [{"type": t, "id": f"west-{i}"} for i, t in enumerate(names)]

    def quiver(z, bound):
        # The alert column never shares the return column's ammunition.
        out = []
        for i in range(2):
            for serial in range(16):
                n = int(digest(["2E/west-stock/v1", level, seed, z, i, serial])[:8], 16)
                if n < 2**32 - 2**32 % bound:
                    out.append(1 + n % bound)
                    break
        require(len(out) == 2, "stock")
        return out

    return {
        "first": group,
        "detail": [d(2), d(3), d(4)],
        "later": other,
        "people": people,
        "stock": {
            p["id"]: quiver(p["id"], 10 if p["type"] == "Wight" else 4) for p in people
        },
    }


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = base.build(root)
    require(p.name == PARENT, "other windows")
    f = opened(p)
    f["west.json"] = encode(
        [
            read(roving.BOOK, roving.ZONE + k)
            for k in (
                "/5/entries/6/entries/4",
                "/5/entries/7",
                "/9/entries/5/entries/2",
            )
        ]
    )
    app = "doomvault_approach.mjs"
    mark = "  const kinds=new Map(group.people.map"
    change(
        f,
        app,
        [
            (mark, (HERE / "vault_rise.js.inc").read_text() + "\n" + mark),
            (
                "  const column=[...kinds.keys()];",
                "  const column=[...kinds.keys()];\n  for(const a of sweep.people)kinds.set(a.id,a.type);",
            ),
            (
                "    for(const id of column){\n      if(prisoners",
                """    for(const {id,type}of sweep.people){
      spawn(id,type,stage);hostile.get(id).ready=false;
    }
    addKey('west-key',incoming[0],[B],'area32');
    for(const id of column){
      if(prisoners""",
            ),
            (
                "profile==='Wight'&&start!=='bend34'",
                "profile==='Wight'&&start!=='bend34'&&start!==stage",
            ),
            (
                "r?.profile==='Wight'&&r.home!=='bend34'",
                "r?.profile==='Wight'&&r.home!=='bend34'&&r.home!==stage",
            ),
            (
                "Object.entries(group.stock)",
                "Object.entries({...group.stock,...sweep.stock})",
            ),
            (
                "    installExile(adapters,mutation,yes);",
                "    installMarch(npcAction,yes);\n    installExile(adapters,mutation,yes);",
            ),
            (
                "    if(replacements.includes(id))return null;",
                """    if(incoming.includes(id)){
      if(at(id)===threshold&&empty(id)&&intruders.some(g=>able(g)&&visible(id,g)))return 'area32';
      return null;
    }
    if(replacements.includes(id))return null;""",
            ),
            (
                "      closeDistance();",
                "      closeDistance();westArrival();varWarning();if(stop())return;",
            ),
            (
                "    if(stop()||clock()>=horizon)return;",
                "    if(stop()||clock()>=horizon)return;",
            ),
            (
                "  const thisApproach={keys,",
                "  const thisApproach={issueCue,linked:()=>varAt!==null,clash:()=>incoming.some(i=>committed.has(i)),keys,",
            ),
            (
                "level===1&&w.proposal.skipRise&&",
                "level===1&&(w.proposal.skipRise||firstSeen!==null)&&",
            ),
        ],
    )
    change(
        f,
        "doomvault.mjs",
        [
            (
                "    lookout,lastChance,",
                "    issueCue:full.issueCue,linked:full.linked,clash:full.clash,lookout,lastChance,",
            ),
            (
                "['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))",
                """(['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))||
          proposal.watchRest&&['area32','area31'].includes(at(o.actorId))&&clock()<3600&&
          ['wizard','warlock','rogue'].includes(o.actorId)&&!full.view(o.actorId).enemies.some(g=>!g.down||g.unstable))""",
            ),
        ],
    )
    m = "doomvault_approach_policy.mjs"
    mark = "function tend(p,id,options){"
    change(
        f,
        m,
        [
            (
                mark,
                (HERE / "vault_rise_policy.js.inc").read_text()
                + "\n"
                + mark
                + "\n  let rested=false;",
            ),
            (
                "    const answer=p.lookout(id,options.quietClock);",
                """    if(options.watchRest&&!rested){
      rested=true;p.waitRound();
      const watching=party.filter(i=>p.view(i).attempts.some(is('short-rest')));
      if(watching.length)p.rest(watching);
      return null;
    }
    const answer=p.lookout(id,options.quietClock);
    if(answer==='alert'&&where(p,id)==='area32'){
      options.check('west');
      return answerAlarm(p,options.hears);
    }""",
            ),
            ("  for(let i=0;i<20;i++){", "  for(let i=0;i<32;i++){"),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        base.driver()
        .replace(
            "proposal:{shield:",
            "proposal:{picket:q.picket,watchRest:q.watchRest,shield:",
        )
        .replace("p,{check,ward:", "p,{check,hears:q.hears,watchRest:q.watchRest,ward:")
        .replace(
            " return {q,windows,",
            """ const west=r.history.filter(e=>e.kind.startsWith('west-'));
 const visitorsWest=r.positions.filter(e=>e.id.startsWith('west-'));
 const hitsWest=r.damage.filter(e=>e.id.startsWith('west-'));
 const trailKey=r.keys.find(e=>e.id==='west-key');
 const dutyTime=r.restReceipts;
 return {q,west,visitorsWest,hitsWest,trailKey,dutyTime,windows,""",
        )
    )


def cases(records):
    for q in base.cases(records):
        # The surge on the primary route already verified in the preceding
        # report. Include every timing control for this same opening.
        if q["level"] != 9 or q["seed"] != 12:
            continue
        for watchRest in (False, True):
            for hears in (False, True):
                yield q | {"picket": picket(q), "watchRest": watchRest, "hears": hears}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "rise", list(cases(rejoin.frozen()))
    )
