"""Conduit actions and ongoing payment. Trigger a return draw only for a real arrival."""

import sys
from pathlib import Path

from . import (
    legion_draw,
    legion_stock,
    rejoin,
    roving,
    roving_alert,
    vault_confirm,
    vault_repeat,
)
from . import sentinel_prevent as prior
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "6b6d54d2e9533f326fb6ba2b3dbe14b87bba36678957a7966997ae48cd2344bc"


def patrol(q, level=2):
    x = roving_alert.Occasion(
        "party", "g31-g33", 14412, "hall", "post", level, level, True
    )
    m = roving_alert.draw(x, q["level"], q["seed"])
    require(m["detail"] == "link" and m["kind"] == "legion", "different patrol")
    dice = [legion_draw.die(q, i, 6) for i in (4, 5)]
    out = q["detail"] | {"kind": "link", "people": legion_draw.column("link", dice)}
    return out | {"stock": legion_stock.stock(q | {"detail": out})}


def build(root):
    prev = root / "vault" / PARENT
    if not prev.exists():
        prev = prior.build(root)
    require(prev.name == PARENT, "different dispatch")
    f = opened(prev)
    f["connection.json"] = encode(
        [
            read("bestiary/bestiary-tftyp.json", "/monster/113"),
            read("bestiary/bestiary-tftyp.json", "/monster/13"),
            read("class/class-rogue.json", "/classFeature/37"),
            read(roving.BOOK, roving.ZONE + "/5/entries/7"),
            *[
                read("spells/spells-xphb.json", "/spell/" + str(i))
                for i in (79, 103, 140, 143, 295)
            ],
        ]
    )
    change(
        f,
        "doomvault.mjs",
        [
            (
                "signalLink:()=>{bookAlert++;materialStop=true;}",
                "signalLink:()=>{bookAlert++;}",
            )
        ],
    )
    change(
        f,
        "turn_authority.mjs",
        [
            (
                "      if(plan.afterEnemyHit",
                """      if(plan.varWindow&&plan.channel==='reaction'&&plan.occupancy===0)
        return ['wizard','warlock'].includes(id)&&r.m.actor.react&&!resting(id);
      if(plan.afterEnemyHit""",
            )
        ],
    )
    app = "doomvault_approach.mjs"
    mark = "  function varWarning(){"
    change(
        f,
        app,
        [
            (mark, (HERE / "sentinel_spell.js.inc").read_text() + "\n" + mark),
            (
                "    if(!live.length)return;\n    varAt=clock();",
                """    if(!live.length){
      const people=incoming.filter(g=>kind(g)==='Dread Warrior'&&able(g)&&heldOff(g));
      if(people.length&&opt.delayAlert&&!passedCheck.size){
        for(const g of people)passedCheck.add(g);
        w.signalLink();
        note('proxy-awareness',{people,book:w.book()});
      }
      return;
    }
    varAt=clock();""",
            ),
            (
                "    w.signalLink();\n    note('west-link'",
                "    if(!passedCheck.size)w.signalLink();\n    note('west-link'",
            ),
            (
                "    note('west-options',{threats});",
                "    note('west-options',{threats});\n    for(const g of live)linkHost(g);",
            ),
            ("linked:()=>varAt!==null", "linked:()=>false"),
            ("    return linkAt===null;", "    return true;"),
            (
                "      note('var-notice',{id:herald,first:contactAt,book:w.book()});\n      return false;",
                """      note('var-notice',{id:herald,first:contactAt,book:w.book()});
      linkHost(herald);
      return true;""",
            ),
            (
                "level!==0&&!(level===1",
                "level!==0&&!(level===2&&group.kind==='link')&&!(level===1",
            ),
            (
                "    if(group.kind==='unbound')",
                "    if(group.kind==='link'&&level!==2)throw Error('unearned escalation');\n    if(group.kind==='unbound')",
            ),
            (
                "    installPrevention(adapters,mutation,yes);",
                "    installPrevention(adapters,mutation,yes);\n    installProxy(npcAction,adapters,mutation,yes);",
            ),
            (
                "if(op==='2e-guard-attack')completeGuard(id);",
                "if(op==='2e-guard-attack')completeGuard(id);if(op==='borrow-action')castThrough(id);",
            ),
            (
                "          }else if(able(id)&&(guardAttack(id).length||npcDestination(id)))",
                """          }else if(canBorrow(id)){
            act(id,['borrow-action']);
            if(lastProxy.get(id)!==clock())throw Error('lost enemy action');
          }else if(able(id)&&(guardAttack(id).length||npcDestination(id)))""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        prior.driver()
        .replace(
            "proposal:{lesson:q.lesson",
            "proposal:{proxy:q.proxy,delayAlert:q.delayAlert,lesson:q.lesson",
        )
        .replace("detail:q.detail,lag:", "detail:q.returnGroup,lag:")
        .replace(
            " return {q,lessons,",
            """ const contest=r.history.filter(x=>x.kind.startsWith('proxy-'));
 const borrowed=audit.filter(e=>e.type==='completion'&&['borrow-action','cast-counterspell'].includes(e.adapterId)).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.declaration?.opportunityId??null,e.payment?.cost?.rank??null]);
 const blastsTaken=r.damage.filter(h=>h.spellOrigin==='proxy');
 return {q,contest,borrowed,blastsTaken,lessons,""",
        )
    )


def candidates(records):
    for base in (vault_repeat, vault_confirm):
        for q in base.cases(records):
            if q["chosen"] == "rested" and q["retry"]:
                yield q


def trials(q, proxy="guard", lesson=False):
    return q | {
        "proxy": proxy,
        "lesson": lesson,
        "delayAlert": lesson,
        "returnGroup": patrol(q),
    }


def cases(records):
    # Select only observed entries into a live link, never by their later outcome.
    from . import conduit_report

    _, _, windows = conduit_report.source_records(records)
    pending = {(row["mode"], row["retry"]) for row in windows if row["observedLink"]}
    require(len(pending) == 64, "changed parent")
    for q in candidates(records):
        if (q["lane"], q["retry"]) in pending:
            for policy in ("guard", "observe"):
                yield trials(q, policy)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), code, driver(), "channel", list(cases(rejoin.frozen()))
    )
