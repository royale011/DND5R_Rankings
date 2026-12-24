"""Paired slot ceiling and stationary Spirit Guardians controls, return only."""

import json
import sys
from pathlib import Path

from . import handoff_door, roving
from . import legion_edition as parent
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import ROOT, sha
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = "7557bb9ceba833affdbce60788b3a13822269fd3ce7ef9a80bfe86bf4d38011c"
SPELL = "62164ee87c51a63a91017182a07380688e1c49cff0a3c9a9ea1091c03988eb04"
TESTS = ("flex", "ending", "onset")


def build(root):
    path = root / "vault" / PARENT
    if not path.exists():
        path = parent.build(root)
    require(path.name == PARENT, "mobile post")
    f = opened(path)
    source = "spells/spells-xphb.json"
    row = read(source, "/spell/322")
    require(
        row["name"] == "Spirit Guardians" and digest(row) == SPELL, "wrong emanation"
    )
    packet = json.loads(f["doomvault.json"])
    local = "5etools-src/data/" + source
    packet["rules"][row["name"]] = {
        "row": row,
        "ref": local + "#/spell/322",
        "sha256": SPELL,
        "documentSha256": sha((ROOT / local).read_bytes()),
    }
    f["doomvault.json"] = encode(packet)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "&&!a.con,'unbound force",
                "&&(!a.con||h.id==='cleric'&&a.con==='Spirit Guardians'),'unbound force",
            ),
            (
                "if(a.hp>0)a.hit(h.amount,dice);",
                """if(a.hp>0&&a.con==='Spirit Guardians')full.checkFocus(a,h.amount,h.by);
        else if(a.hp>0)a.hit(h.amount,dice);""",
            ),
        ],
    )
    m = "doomvault_approach.mjs"
    change(
        f,
        m,
        [
            (
                "  function closeDistance(){",
                (HERE / "legion_spirits.js.inc").read_text()
                + "  function closeDistance(){",
            ),
            ("walkCost,afterHit,withstand,", "walkCost,afterHit,withstand,checkFocus,"),
            (
                "    movement(npcAction,yes);",
                "    movement(npcAction,yes);\n    installGuardians(adapters,mutation,yes);",
            ),
            (
                "        if(effect==='shards'){",
                """        if(effect==='spirits'){
          if(!inField(id))throw Error('missed field ending');
          const p=guardianPulse([id],field.rank,'end');
          return yes(stageHits(p.hits),p,p.throws);
        }
        if(effect==='shards'){""",
            ),
            (
                "        if(p.effect==='shards'){",
                "        if(p.effect==='spirits')emitPulse(p);\n        if(p.effect==='shards'){",
            ),
            (
                "          if(prior!=='33'",
                """          if(field&&prior!=='33'&&area(id)==='33')throw Error('new creature entered');
          if(inField(id)&&able(id)){
            const turn=current(id);
            if(!turn||turn.at!==undefined&&turn.at!==clock())throw Error('no enemy turn');
            world('spirits',id,wardName);
          }
          if(prior!=='33'""",
            ),
            (
                "    if(combatAt===null&&(intruders",
                "    finishField();\n    if(combatAt===null&&(intruders",
            ),
            (
                "    hearsMovement:advanceAt",
                "    returning:!!visit&&area(id)==='33',\n    hearsMovement:advanceAt",
            ),
            (
                "    if(meleeOnly(id)&&targets.length",
                "    if(meleeOnly(id)&&(!inField(id)||body(id).speed/2>=5)&&targets.length",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "      if(id==='cleric'){\n        const wounded",
                """      if(id==='cleric'&&v.visible.returning){
        const chosen=a.filter(is('cast-spirit-guardians',{route:'slot'})).sort((x,y)=>x.rank-y.rank)[0];
        if(chosen)return chosen;
      }
      if(id==='cleric'){
        const wounded""",
            ),
            (
                "        if(offset)return offset;",
                """        if(offset)return offset;
        if(v.visible.returning&&seen.filter(t=>t.at==='area33').length>=3){
          const last=a.find(is('cast-fireball',{target:'line33',route:'slot',rank:5}));
          if(last)return last;
        }""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    script = parent.driver()
    require(script.count("return {q,patrolHits,") == 1, "history")
    return script.replace(
        "return {q,patrolHits,",
        """const field=r.history.filter(e=>e.kind.startsWith('spirits-'));
 const remaining=day.party.actors.map(m=>[m.id,m.actor.con]);
 return {q,field,remaining,patrolHits,""",
    )


def possible(e, q):
    return bool(
        e
        and (
            len(e.blocking) >= 3
            or sum(x["type"] != "Commoner" for x in q["detail"]["people"]) >= 3
        )
    )


def adapt(q, tactic):
    require(tactic in TESTS, "policy")
    return q | {"detail": q["detail"] | {"tactic": tactic}}


def cases(base, sample=False):
    for k, e, _kind, _dice, q in parent.draw.cases(base):
        if not possible(e, q):
            continue
        if sample and k[0:3] not in (
            ("entrance", 9, 310027),
            ("post", 10, 2),
            ("post", 10, 32),
            ("entrance", 9, 28),
        ):
            continue
        for t in TESTS:
            yield adapt(q, t)


def run(root, n, name="field", sample=False):
    code = build(root)
    print(code.name, digest(driver()), flush=True)
    handoff_door.execute(root, n, code, driver(), name, cases(roving.sources(), sample))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), *sys.argv[3:])
