"""Conditional crossings through the last bend. The chapter's encounter roll does not itself deal damage."""

import json
import sys
from pathlib import Path

from . import handoff_door, roving, roving_aid, roving_front
from . import legion_draw as draw
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import ROOT, sha
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "f3c28c88e421922b4555132df59a79fd9b6bc8c689fa4b85c88aef91da64a30e"
EXTRA = {
    "Skeleton": (
        359,
        "d17a72a1bb7f025e4cb7133f2f1c45f0d4ecb12dda6b6c972e02ef4a8d9160e3",
    ),
    "Zombie": (449, "d66b588235b01fcff14c6ac99613c437dbaef3bf14b943ee95c1cd0b8b462cf0"),
}


def sources():
    book = "bestiary/bestiary-mm.json"
    path = "5etools-src/data/" + book
    check = sha((ROOT / path).read_bytes())
    out = {}
    for name, (i, expected) in EXTRA.items():
        pointer = f"/monster/{i}"
        row = read(book, pointer)
        require(row["name"] == name and digest(row) == expected, "different stat block")
        out[name] = {
            "row": row,
            "ref": path + "#" + pointer,
            "sha256": expected,
            "documentSha256": check,
        }
    return out


def build(root):
    parent = root / "vault" / PARENT
    if not parent.exists():
        parent = roving_aid.build(root)
    require(parent.name == PARENT, "wrong triage branch")
    f = opened(parent)
    binding = json.loads(f["doomvault.json"])
    binding["rules"].update(sources())
    f["doomvault.json"] = encode(binding)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "book:()=>bookAlert,",
                "book:()=>bookAlert,signalLink:()=>{bookAlert++;materialStop=true;},",
            ),
            (
                "const drop=new Set(extraDrops);",
                "const drop=new Set(extraDrops),prior=new Map();",
            ),
            (
                "if(a.hp>0&&h.amount-Math.min",
                """const hp=prior.get(h.id)??a.hp;
      full?.withstand(h,hp);
      prior.set(h.id,h.stand?1:Math.max(0,hp-h.amount));
      if(!h.stand&&hp>0&&h.amount-Math.min""",
            ),
            (
                "for(const h of hits){const a=body(h.id),before=health(h.id);",
                """for(const h of hits){const a=body(h.id),before=health(h.id);
      if(a.dead&&h.beam)continue;""",
            ),
            (
                "a.hp=Math.max(0,a.hp-h.amount);if(a.hp===0",
                "a.hp=h.stand?1:Math.max(0,a.hp-h.amount);if(a.hp===0",
            ),
            (
                "function ownTurn(id,policy){need(",
                "function ownTurn(id,policy){if(materialStop)return {at:clock()};need(",
            ),
            (
                "slotSpent.get(id)??0));settle(id);",
                "slotSpent.get(id)??0));if(materialStop)return {at:clock()};settle(id);",
            ),
        ],
    )
    file = "doomvault_approach.mjs"
    code = f[file].decode()
    old = code[
        code.index("  // Independent moving patrol") : code.index(
            "  const plan=w.proposal.dispatch;"
        )
    ]
    change(
        f,
        file,
        [
            (old, (HERE / "legion_column.js.inc").read_text()),
            (
                "  Gnoll:{melee:",
                """  Skeleton:{ranged:[4,dicePart(1,6,2),80,320]},
  Zombie:{melee:[3,dicePart(1,6,1,'bludgeoning'),5,5]},
  'Dread Warrior':{melee:[4,dicePart(1,8,2,'slashing'),5,5,2],ranged:[4,dicePart(1,6,2),30,120]},
  'patrol-caster':{ranged:[5,dicePart(1,8,3,'necrotic'),120,120,2]},
  Gnoll:{melee:""",
            ),
            (
                "      spawn(id,patrolSpec.type,'bend34');",
                """      if(prisoners.includes(id)){
        const hp=rules.Commoner.row.hp.average;
        rows.push(add(id,'Commoner','bend34',{hp,maxHp:hp,speed:rules.Commoner.row.speed.walk}));
        continue;
      }
      spawn(id,kind(id),'bend34');""",
            ),
            (
                "    addKey('wandering-key'",
                "    if(column.length)addKey('wandering-key'",
            ),
            ("walkCost,afterHit,canRest", "walkCost,afterHit,withstand,canRest"),
            ("column.includes(target)&&patrolSpec.type==='Wight'", "undead(target)"),
            (
                "column.includes(id)&&patrolSpec.type==='Wight'?600:5",
                "undead(id)?rangedProfile(id)[3]:5",
            ),
            ("column.includes(id)&&patrolSpec.type==='Wight'", "kind(id)==='Wight'", 2),
            (
                "const a=attacks[hostile.get(id).profile];",
                "const a=attacks[kind(id)==='Deathlock Wight'?'patrol-caster':hostile.get(id).profile];",
            ),
            (
                "?longbow:attacks[hostile.get(id).profile]?.ranged;",
                "?longbow:attacks[kind(id)==='Deathlock Wight'?'patrol-caster':hostile.get(id).profile]?.ranged;",
            ),
            (
                "const adv=advantage||paralyzed.has(target)",
                "const adv=advantage||kind(target)==='Troll'&&body(target).hp===0||paralyzed.has(target)",
            ),
            ("if(h.id==='troll35'&&h.amount", "if(troll(h.id)&&h.amount"),
            ("id==='troll35'&&i===0", "troll(id)&&i===0"),
            (
                "if(!targets.length||guardAttack(id).length||id!=='troll35')",
                """if(meleeOnly(id)&&targets.length&&from==='area33'&&clock()>contactAt&&targets.some(g=>at(g)==='g33-rim'))return 'press33';
    if(!targets.length||guardAttack(id).length||id!=='troll35')""",
            ),
            (
                "        combatAt=null;",
                """        combatAt=null;
        if(!beforeNext())return;
        if(contactAt!==null)for(const g of trolls)if(!body(g).dead&&clock()>contactAt)world('troll',g,'Troll');""",
            ),
            (
                "note('troll-regeneration',{before",
                "note(p.id==='troll35'?'troll-regeneration':'patrol-healing',{actor:p.id,before",
            ),
            (
                "fireHit.has('troll35')||intruders",
                "trolls.some(id=>contactAt!==null&&!body(id).dead&&body(id).hp===0)||fireHit.has('troll35')||intruders",
            ),
            (
                "intruders.every(g=>area(g)!=='33'",
                "safeCrowd(id,'line33')&&intruders.every(g=>area(g)!=='33'",
            ),
            (
                "      pcIds.some(g=>(id===g",
                "      !safeCrowd(id,point)||pcIds.some(g=>(id===g",
            ),
            (
                "for(const g of [...intruders,'phaia','kelson',...hostile.keys()]",
                "for(const g of [...intruders,'phaia','kelson',...prisoners,...hostile.keys()]",
            ),
            (
                "at:at(g),distance:dist(id,g),",
                "at:at(g),distance:dist(id,g),unstable:troll(g)&&column.includes(g)&&!body(g).dead,",
            ),
            (
                "let amount=0;const close=visibleTargets",
                """let amount=0;
          const separate=['Zombie','Dread Warrior'].includes(kind(target));
          const close=visibleTargets""",
            ),
            (
                "if(q.hit)amount+=dice.sum((q.critical?2:1)*(name==='Fire Bolt'?2:1),10);",
                """if(q.hit){
              const raw=dice.sum((q.critical?2:1)*(name==='Fire Bolt'?2:1),10);
              if(separate)hits.push(hit(target,raw,name==='Fire Bolt'?'fire':'force',name,{by:id,critical:q.critical,beam:i+1}));
              else amount+=raw;
            }""",
            ),
        ],
    )
    # No shots at shackled civilians. At a visible fallen troll let the caster
    # use fire, and confirm the end of regeneration before the next operation.
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "  const current=v=>v.visible.enemies.filter(e=>!e.down);",
                "  const current=v=>v.visible.enemies.filter(e=>!e.down||e.unstable);",
            ),
            (
                "g=>!g.down&&!evade.includes(g.id)",
                "g=>(!g.down||g.unstable)&&!evade.includes(g.id)",
            ),
            (
                "      if(!seen.length)return null;",
                """      if(!seen.length)return null;
      if(seen.every(g=>g.unstable&&g.down))return a.find(is('cast-fire-bolt',{target:seen[0].id}))??null;""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    old = roving_front.driver()
    return old.replace(
        " const extraKey=r.keys.find(e=>e.id==='wandering-key');",
        """ const extraKey=r.keys.find(e=>e.id==='wandering-key')??null;
 const patrolHits=r.damage.filter(h=>h.id.startsWith('roaming-'));
 const pending=r.history.filter(e=>['patrol-healing','var-notice'].includes(e.kind));""",
    ).replace(
        "return {q,actions,blasts,", "return {q,patrolHits,pending,actions,blasts,"
    )


def run(root, n, name="outpost", sample=False):
    code = build(root)
    seen = set()

    def cases():
        for key, e, group, dice, q in draw.cases(roving.sources()):
            if not q:
                continue
            signature = (group, key[-1])
            if sample and signature in seen:
                continue
            seen.add(signature)
            yield q

    print(code.name, digest(driver()), flush=True)
    handoff_door.execute(root, n, code, driver(), name, cases())


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
