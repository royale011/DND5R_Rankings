"""One earned fourth-level protection, before any enemy or attack rolls are known."""

import sys
from pathlib import Path

from . import rejoin
from . import rejoin_reserve as parent
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "4ce42b8efdaa3b05401f895952c308f1aa38b4a2624583a09795a3adabee0314"
ARMS = {
    "keep": (0, "none", None),
    "aid2": (2, "rogue", None),
    "aid4": (4, "rogue", None),
    "aid4-runner": (4, "warlock", None),
    "ward-key": (0, "none", "wizard"),
    "ward-medic": (0, "none", "cleric"),
}


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = parent.build(root)
    require(p.name == PARENT, "wrong lower slot policy")
    f = opened(p)
    row = read("spells/spells-xphb.json", "/spell/91")
    require(
        row["name"] == "Death Ward" and row["source"] == "XPHB" and row["level"] == 4,
        "wrong protection",
    )
    f["vigilance.json"] = encode(row)
    a = "  const examined=new Map();"
    change(
        f,
        "doomvault.mjs",
        [
            (a, (HERE / "horizon_ward.js.inc").read_text() + a),
            ("bindApproach({proposal,", "bindApproach({proposal,protectedNow,"),
            (
                "prior.set(h.id,h.stand?1:Math.max(0,hp-h.amount));",
                """const shielded=protectedNow(h.id)&&hp>0&&h.amount>=hp+(a.temp??0)&&
        !hits.slice(0,hits.indexOf(h)).some(z=>z.warded);
      if(shielded)h.warded=true;
      prior.set(h.id,h.stand||shielded?1:Math.max(0,hp-h.amount));""",
            ),
            (
                "if(!h.stand&&hp>0&&h.amount-Math.min(a.temp??0,h.amount)>=a.hp)",
                "if(!h.stand&&!h.warded&&hp>0&&h.amount-Math.min(a.temp??0,h.amount)>=hp)",
            ),
            (
                "full.checkFocus(a,h.amount,h.by);",
                "full.checkFocus(a,h.amount,h.by,h.warded);",
            ),
            (
                "      full?.afterHit(h);",
                "      if(h.warded)spendWard(a,h,before);\n      full?.afterHit(h);",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "function checkFocus(a,amount,striker){",
                "function checkFocus(a,amount,striker,warded){",
            ),
            (
                "    if(a.con!==wardName)field.broken=true;",
                """    if(warded&&faces[0].face+faces[0].mod>=faces[0].dc)a.con=wardName;
    if(a.con!==wardName)field.broken=true;""",
            ),
            (
                "faces,active:a.con===wardName,hp:a.hp",
                "faces,active:a.con===wardName,hp:warded?1:a.hp",
            ),
            ("      let now=target;", "      let now=target,projectedWard=false;"),
            (
                "        const after=Math.max(0,before-amount);",
                """        const firstZero=before>0&&amount>=before&&!projectedWard&&w.protectedNow(now);
        const after=firstZero?1:Math.max(0,before-amount);
        if(firstZero)projectedWard=true;""",
            ),
        ],
    )
    start = "  if(options.boost&&!chooseOne"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                start,
                """  if(options.ward&&!select(p,'cleric','cast-death-ward',{target:options.ward,rank:4}))throw Error('no protection');
"""
                + start,
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        parent.driver()
        .replace("check,boost:q.boost", "check,ward:q.ward,boost:q.boost")
        .replace(
            " return {q,coaching,",
            """ const wards=r.history.filter(e=>['ward-paid','ward-used'].includes(e.kind));
 const wardHits=r.damage.filter(e=>[W,C,A,'rogue'].includes(e.id))
    .map(h=>[h.at,h.id,h.by??null,h.before.hp,h.amount,h.after.hp,h.warded??false,h.after.dead]);
 const watch=audit.filter(e=>e.type==='completion'&&['cast-aid','cast-death-ward','cast-banishment'].includes(e.adapterId))
    .map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.payment?.cost?.slotRank??null,e.declaration.grantId,e.declaration.target??null]);
 const stock=day.party.actors.map(m=>[m.id,m.actor.hd,[...m.actor.p.slots],m.actor.p.stat[2],m.actor.p.speed]);
 return {q,wards,wardHits,watch,stock,coaching,""",
        )
    )


def cases(records, arms=ARMS):
    for name in arms:
        rank, omit, target = ARMS[name]
        for v in records.values():
            yield v["q"] | {
                "arm": name,
                "white": "fight",
                "passKey": True,
                "quietClock": False,
                "coach": False,
                "boost": rank,
                "omit": omit,
                "ward": target,
                "lower": True,
            }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    jobs = list(cases(rejoin.frozen(), sys.argv[3:] or ARMS))
    rejoin.execute(root, int(sys.argv[2]), code, driver(), "wards", jobs)
