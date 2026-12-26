"""The four paid calls, same day and policy. Read capabilities only after the last receipt."""

import json
import lzma
import sys
from pathlib import Path

from . import handoff_door, roving
from . import legion_after as previous
from . import legion_vigil as vigil
from .chain_catalog import require
from .validation import digest

CODE = previous.PROGRAMS["vigil"][0]
NAMES = ("wizard", "cleric", "warlock", "rogue")


def calls():
    previous.verify()
    with lzma.open(previous.PUBLIC / previous.TAPE) as f:
        source = {(tag, k): v for tag, k, v in map(json.loads, f)}

    def get(q):
        return source["longer", digest(q)] | {"q": q}

    rows = {}
    for q in vigil.requests(roving.sources(), get):
        if not q["assist"]:
            continue
        v = source["vigil", digest(q)]
        if v["stop"] != "requested":
            continue
        require(
            v["calls"][-1]["received"]
            and v["calls"][-1]["at"] == v["at"]
            and v["calls"][-1]["receiver"] == "syranna",
            "wrong intervention",
        )
        k = q["level"], q["seed"]
        require(k not in rows, "duplicate request")
        rows[k] = q, v
    require(len(rows) == 4, "revisit contact conditions")
    return dict(sorted(rows.items()))


def driver():
    text = vigil.driver()
    at = " return {q,calls,vigil,examinations,court,"
    require(text.count(at) == 1, "new trace")
    return text.replace(
        at,
        """ const register=day.party.actors.map(m=>{
    const id=m.id,a=m.actor,s=m.access();
    const view=p.view(id);
    const skill='Sleight of Hand';
    const arc='Arcana';
    const held=view.visible.held;
    const grants=s.grants.filter(g=>g.acquisition==='acquired'&&
      ['Guidance','Find Familiar','Dimension Door',"Tenser's Floating Disk",'Enhance Ability','Polymorph','Enlarge/Reduce','Raise Dead','Revivify'].includes(g.resource))
      .map(g=>[g.resource,g.route,g.book??null]);
    return {id,held,freeAt:day.session.nextOwnTurnAt(id),grants,book:s.longBook,known:[...a.p.known],stats:a.p.stat,slots:[...a.slots],max:[...a.p.slots],
      arc:a.p.mod[arc],floor:a.p.floor[arc],sleight:a.p.mod[skill]??a.p.mod.Sleight,
      deft:a.p.floor[skill]??a.p.floor.Sleight,hd:a.hd,exhaustion:a.exhaust,speed:a.p.speed,rests:a.shortCount,
      trained:Array.from(a.p.trained??[]),used:[...a.used],maximum:a.p.hp,
      opportunity:!!view.facts.find(f=>f.subject==='court'&&f.predicate==='doors-seen')};
 });
 const supplies=['wizard-book','wizard-pouch','warlock-pouch','cleric-pouch','quiver','shortbow'].map(i=>[i,day.session.position(i).holder]);
 const beforeDeath=r.history.filter(e=>e.kind==='approach-save'&&e.actor==='cleric'&&e.after.dead).map(e=>e.at);
 const summary={register,supplies,beforeDeath,active:r.keys.map(k=>[k.id,k.position.at,k.position.holder,k.zones,k.destroyed])};
 return {q,summary,calls,vigil,examinations,court,""",
    )


def run(root, n):
    code = vigil.build(root)
    require(code.name == CODE, "new source")
    print(CODE, digest(driver()), flush=True)
    handoff_door.execute(
        root, n, code, driver(), "soul", [q for q, _ in calls().values()]
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
