"""2E following the actual first contact. No assumed prisoner identity or automatic execution."""

import sys
from pathlib import Path

from strength.adventure import refuge_search as parent
from strength.adventure import rejoin, roving
from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import digest, encode

PARENT = "c5686d76d9c1cf8838b537b7d8c4c52ad801cec32716f8c3b6d9b156edbc5b0c"
HERE = Path(__file__).parent
camp = parent.relief.camp
ARMS = ("keep", "check", "attack", "finish")


def edition(folder):
    d = folder / "vault" / PARENT
    if not d.exists():
        d = parent.build(folder)
    require(d.name == PARENT, "unexpected search")
    f = opened(d)
    sources = read(roving.BOOK, roving.ZONE + "/4/entries/4/entries/2")
    require("kill the intruders" in sources, "unverified orders")
    f["orders.json"] = encode(sources)
    f["life_runtime.mjs"] = (camp.HERE / "life_runtime.mjs").read_bytes()
    change(
        f,
        camp.DAY,
        [
            (
                "import {bindApproach}",
                "import {injureAtZero} from './life_runtime.mjs';\nimport {bindApproach}",
            ),
            (
                "else if(h.amount>0){a.temp-=Math.min(a.temp,h.amount);if(a.stable){",
                "else if(h.amount>0){if(a.stable){",
            ),
            (
                """            a.stable=false;a.failures=0;a.successes=0;
          }
          a.failures++;a.dead=a.failures>=3||h.amount>=a.p.hp;}""",
                """          }
          injureAtZero(a,h.amount,Boolean(h.critical));}""",
            ),
            (
                "        if(local)notes('fog-death-save'",
                """        if(a.stable){a.failures=0;a.successes=0;}
        if(local)notes('fog-death-save'""",
            ),
            (
                "    investigate:full.investigate,",
                "    bedside:full.bedside,investigate:full.investigate,",
            ),
        ],
    )
    change(
        f,
        camp.ROOM,
        [
            (
                "filter(g=>area(g)!=='31'||g==='phaia'",
                "filter(g=>area(g)!=='31'||incoming.includes(g)||g==='phaia'",
            ),
            (
                "laboratoryCeasefire:area(id)==='31'&&flight,",
                "laboratoryCeasefire:area(id)==='31'&&flight&&!incoming.some(g=>able(g)&&visible(id,g)),",
            ),
            (
                "  let checkedDoor=false;",
                (HERE / "bedside.js.inc").read_text().strip()
                + "\n  let checkedDoor=false;",
            ),
            (
                "    npcAction('relief-approach',",
                """    npcAction('relief-check',REF,id=>id===scout&&able(id)&&bedsideContact()?[{}]:[],()=>yes(),
      ()=>note('relief-examine',{actor:scout,visible:visible(scout,owner)}));
    npcAction('relief-approach',""",
            ),
            (
                "  const thisApproach={investigate,",
                "  const thisApproach={bedside,investigate,",
            ),
            (
                "    const r=hostile.get(id);\n    if(!r?.ready",
                """    if(bedAttack&&id===scout)return at(id)==='area31'&&visible(id,owner)&&!body(owner).dead&&
      dist(id,owner)<=weapon(id,owner)?.[3]?[{target:owner}]:[];
    const r=hostile.get(id);
    if(!r?.ready""",
            ),
            (
                "const adv=advantage||kind(target)==='Troll'",
                "const asleep=!!member(target)&&(body(target).hp===0||bedAttack&&target===owner&&projectedDown)&&!body(target).dead;\n    const adv=advantage||asleep||kind(target)==='Troll'",
            ),
            (
                "critical:hit&&(face===20||paralyzed.has(target)&&near)",
                "critical:hit&&(face===20||(paralyzed.has(target)||asleep)&&near)",
            ),
            (
                "!inCourt(owner)||!handForIcon()",
                "(!inCourt(owner)&&!bedsideContact())||!handForIcon()",
            ),
            (
                "      const u=id==='urn-wight'",
                """      if(bedAttack&&id===scout)note('relief-attack',{checks,steps,bow:limited,remaining:loads.get(id)??null});
      const u=id==='urn-wight'""",
            ),
            (
                "        const q=rollAttack(id,now,mod,distance,distance>short||close,pack);",
                """        projectedDown=Boolean(bedAttack&&i>0&&before===0);
        const q=rollAttack(id,now,mod,distance,distance>short||close&&!projectedDown,pack);
        projectedDown=false;
        if(bedAttack&&q.hit)bedHit=true;""",
            ),
            (
                "if(i>0&&(remaining.get(now)??1)<=0){",
                """if(i>0&&(remaining.get(now)??1)<=0&&
           !(bedAttack&&id===scout&&(bedAttack==='finish'||!hits.length))){""",
            ),
        ],
    )
    change(
        f,
        camp.POLICY,
        [
            (
                "    return 'contact at bed';",
                (HERE / "bedside_policy.js.inc").read_text().strip(),
            ),
        ],
    )
    return seal(folder / "vault", f)


def driver():
    return (
        parent.driver()
        .replace(
            "const settings={searchAfter:",
            "const settings={bed:q.bed,aid:q.aid,searchAfter:",
        )
        .replace(
            "const relief={log:helpLog",
            """const bedside=r.history.filter(e=>['relief-attack','relief-examine','relief-reaction','relief-turn','lost-stability','approach-save','healing','relief-found','ammunition'].includes(e.kind)&&e.at>=14484);
 const relief={bedside,log:helpLog""",
        )
    )


def cases(root):
    for q in parent.cases(root, rejoin.frozen()):
        yield q | {"bed": "keep", "aid": "heal"}
        for mode in ARMS[1:]:
            for aid in ("heal", "turn", "both"):
                yield q | {"bed": mode, "aid": aid}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    edition_path = edition(root)
    qs = list(cases(root))
    require(len(qs) == 180, "unverified patrol")
    print(edition_path.name, digest(driver()), flush=True)
    if len(sys.argv) == 4:
        qs = qs[: int(sys.argv[3])]
    rejoin.execute(
        root,
        int(sys.argv[2]),
        edition_path,
        driver(),
        "bed" + edition_path.name[:10] + digest(driver())[:7],
        qs,
    )
