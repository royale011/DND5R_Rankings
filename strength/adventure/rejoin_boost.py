"""A single paid 2024 Aid before entering 33. Omit one known seat, never a selected seed."""

import sys
from pathlib import Path

from . import rejoin
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "72cfd905b2d70073fdde470e0fc0dad804142733082ccbffa26bb51ccebb9577"
NAMES = ("wizard", "cleric", "warlock", "rogue")
ROUTES = ((2, "rogue"), (4, "rogue"), (2, "warlock"), (4, "warlock"))


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = rejoin.build(root)
    require(p.name == PARENT, "expected prior response")
    f = opened(p)
    row = read("spells/spells-xphb.json", "/spell/1")
    require(
        row["name"] == "Aid" and row["source"] == "XPHB" and row["level"] == 2,
        "different spell",
    )
    f["advance-aid.json"] = encode(row)
    anchor = "  const examined=new Map();"
    change(
        f,
        "doomvault.mjs",
        [(anchor, (HERE / "rejoin_boost.js.inc").read_text() + anchor)],
    )
    anchor = "  for(const id of party)if(!moved(p,id,'entry-circle'"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "export function enterOutpost(p){",
                "export function enterOutpost(p,options={}){",
            ),
            (
                "const stopped=enterOutpost(p);",
                "const stopped=enterOutpost(p,options);",
            ),
            (
                anchor,
                """  if(options.boost&&!chooseOne(p,'cleric',d=>d.adapterId==='cast-aid'&&d.rank===options.boost&&
      !d.targets.includes(options.omit)))throw Error('unavailable pre-cast');
"""
                + anchor,
            ),
        ],
    )
    # Real elapsed time in the library counts as dungeon time. Hand back
    # to the encounter adjudicator at the first rise, even partway through an
    # hour. No foreknowledge, interrupted readings earn neither fact.
    change(
        f,
        "doomvault.mjs",
        [
            (
                "sight(observer);reconcile();return actionId;",
                """sight(observer);reconcile();
      if(d.adapterId==='read-quarter'&&bookAlert>0)return 'pending-encounter';
      return actionId;""",
            ),
            (
                "const event=session.nextEventAt(),t=Math.min(to,event??to,...awaiting.values());",
                """const alarm=reader&&bookAlert===0?clock()+14400-insideSeconds:Infinity;
      const event=session.nextEventAt(),t=Math.min(to,alarm,event??to,...awaiting.values());""",
            ),
            (
                "accrue(t);session.advanceTo(t);reconcile();if(reader",
                """accrue(t);session.advanceTo(t);reconcile();
      if(t===alarm&&spent.has(reader)){
        need(session.interrupt(reader,'resolve new alert',ref('area32')),'missing interruption');
        reconcile();
      }
      if(reader""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                f"p.execute(id,{action});",
                f"if(p.execute(id,{action})==='pending-encounter')return 'alert';",
            )
            for action in ("read", "retry")
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        rejoin.driver()
        .replace(
            "reachLaboratory(p,{check,",
            "reachLaboratory(p,{check,boost:q.boost,omit:q.omit,",
        )
        .replace(
            " return {q,branch,",
            """ const invested=r.history.filter(e=>e.kind==='early-aid');
 const cast=audit.find(e=>e.type==='completion'&&e.adapterId==='cast-aid');
 const payment=cast&&[cast.at,cast.actorId,cast.channel,cast.declaration.targets,cast.payment?.cost?.slotRank??null,cast.declaration.grantId];
 const injury=r.damage.filter(e=>[W,C,A,'rogue'].includes(e.id)).map(e=>[e.at,e.id,e.by,e.amount,e.before.hp,e.after.hp,e.after.maxHp]);
 return {q,invested,payment,injury,branch,""",
        )
    )


def cases(records, routes=ROUTES):
    for v in records.values():
        for rank, omit in routes:
            require(omit in NAMES and rank in (2, 4), "unmatched")
            yield v["q"] | {
                "white": "fight",
                "passKey": True,
                "quietClock": False,
                "boost": rank,
                "omit": omit,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen()))
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "boost", jobs)
