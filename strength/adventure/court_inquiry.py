"""Search from ordinary observations, without handing the GM's cell key to the party."""

import json
import sys
from pathlib import Path

from . import court_watch as watch
from . import handoff_door, terms, truce_shelf
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "a0769f2b481a7a71c0fe70e3b9014d41aace162481784d9249846d3c52dd1fc4"
HERE = Path(__file__).parent
SOURCES = ("d9", "d6", "personal")


def files_at(parent):
    require(parent.name == PARENT, "unverified placement")
    files = opened(parent)
    files["court_route.mjs"] = (HERE / "court_route.mjs").read_bytes()
    spec = json.loads(files["doomvault.json"])
    f, p = truce_shelf.DOORS
    row = read(f, p)
    require(row["name"] == "Normal Doors", "doors")
    spec["rules"]["Normal Doors"] = dict(
        ref="5etools-src/data/" + f + "#" + p, row=row, sha256=digest(row)
    )
    files["doomvault.json"] = encode(spec)
    a = "doomvault_approach.mjs"
    files[a] = b"import {ring,lengths} from './court_route.mjs';\n" + files[a]
    change(
        files,
        a,
        [
            (
                "  const keys=[];",
                """  // Perimeter-only path after returning north from room 31.
  // Every door has a generic inside position, even if no useful book exists.
  for(const n of ring)loc('survey-'+n,'32',B,[40,0,0]);
  for(let j=0;j<ring.length;j++){
    const n=ring[j],next=ring[(j+1)%ring.length];
    link('survey-'+n,'survey-'+next,lengths[j]);
    if(n[0]==='d'){
      loc('shelf-'+n,'32',B,[40,0,0]);link('survey-'+n,'shelf-'+n,5);
    }
  }
  link('area31','survey-north',30);
  const keys=[];""",
            ),
            (
                "&&!e.to.includes('field'))",
                "&&!e.to.startsWith('survey-')&&!e.to.includes('field'))",
            ),
            (
                "    hazard:area(id)",
                """    undisturbed:area(id)==='32'&&guardsIn('32').length===0&&[...armedCells.keys()].every(g=>body(g).dead),
    hazard:area(id)""",
            ),
        ],
    )
    d = "doomvault.mjs"
    change(
        files,
        d,
        [
            (
                "const binding=JSON.parse(read('doomvault.json'))",
                "const ward=JSON.parse(read('ward.json'));\nconst binding=JSON.parse(read('doomvault.json'))",
            ),
            (
                "        const selected=allocations[target].filter",
                """        // Kelson offers two pieces. Do not skip over the first pair
        // of vault clues when the party did not receive them from Phaia.
        const pool=target==='kelson'&&!loreRevealed.has('vault1')?['vault1','vault2']:allocations[target];
        const selected=pool.filter""",
            ),
            (
                "allocations[target].indexOf(prior)<allocations[target].indexOf(id)&&allocations[target].includes(prior)",
                "pool.indexOf(prior)<pool.indexOf(id)&&pool.includes(prior)",
            ),
            (
                "  ordinary('walk',REF",
                (HERE / "court_discover.js.inc").read_text() + "  ordinary('walk',REF",
            ),
            (
                "    stepCost(o.actorId,full?.walkCost(e)??e.feet)<=moveBudget(o.actorId)",
                """    (!e.to.startsWith('shelf-')||notedDoors.has(e.to.slice(6)))&&
    stepCost(o.actorId,full?.walkCost(e)??e.feet)<=moveBudget(o.actorId)""",
            ),
            (
                "      if(d.event==='sight'){",
                """      if(d.event==='court-sight'){
        need(area(d.actor)==='32'&&able(d.actor),'unseen doors');
        observe(ctx,d.actor,[{sense:'sight',subject:'court',predicate:'doors-seen',value:true}],ref('area32'));
        notes('court-sight',{actor:d.actor,point:at(d.actor)});return;
      }
      if(d.event==='sight'){""",
            ),
            (
                "    const stamp=JSON.stringify([at(id),identityFacts",
                "    findQuarters(id);\n    const stamp=JSON.stringify([at(id),identityFacts",
            ),
            (
                "turnLease.moved+=payload.feet;if(payload.witness)",
                """turnLease.moved+=payload.feet;
      if(at(ctx.actorId).startsWith('survey-')||ctx.attempt.to?.startsWith('survey-')||ctx.attempt.to?.startsWith('shelf-')){
        notes('walk-study',{actor:ctx.actorId,to:ctx.attempt.to,feet:payload.feet,turn:current(ctx.actorId).id,remaining:moveBudget(ctx.actorId)});
      }
      if(payload.witness)""",
                2,
            ),
        ],
    )
    p = "doomvault_approach_policy.mjs"
    files[p] = b"import {order,travel} from './court_route.mjs';\n" + files[p]
    t = files[p].decode()
    change(
        files,
        p,
        [
            (
                "  // Enter with the wizard",
                "  let lastCourtHostile=false;\n  // Enter with the wizard",
            ),
            (
                "    if(v.visible.at==='area32')return v.attempts.find(is('walk',{to:'area31'}))??null;",
                """    if(v.visible.at==='area32'){
      lastCourtHostile=v.visible.enemies.some(e=>!e.down);
      return v.attempts.find(is('walk',{to:'area31'}))??null;
    }""",
            ),
            (
                t[
                    t.index("  if(!arrived)return 'laboratory companions'") : t.index(
                        "  if(!march(p,['area31','g31-rim'])){"
                    )
                ],
                (HERE / "court_visit.js.inc").read_text(),
            ),
        ],
    )
    return files


def build(root):
    return seal(root / "vault", files_at(watch.build(root)))


def driver():
    v = watch.driver()
    require(
        v.count("proposal:{deployment:") == 1
        and v.count("return {q,responses,residents,") == 1,
        "wrong study",
    )
    return (
        v.replace(
            "proposal:{deployment:",
            "proposal:{source:q.source,dispatch:q.dispatch,lead:q.lead,deployment:",
        )
        .replace(
            "reachLaboratory(p,{post:q.post,",
            """reachLaboratory(p,{clockwise:(q.seed%2===0),post:q.post,""",
        )
        .replace(
            "return {q,responses,residents,",
            """const research=r.history.filter(e=>['court-sight','walk-study','checked-room','desk-lore','reading-start','reading-complete','reading-broken','guide-answer'].includes(e.kind));
 const expenses=audit.filter(e=>['completion','interruption','failure'].includes(e.type)&&['open-quarter','check-desk','read-quarter','ask-quarter'].includes(e.adapterId)).map(e=>[e.at,e.actorId,e.adapterId,e.channel,e.type,e.actionId,e.declaration.door??null]);
 const remnant=r.keys.find(x=>x.id==='key-35').position;
 return {q,research,expenses,remnant,responses,residents,""",
        )
    )


def approaches(policy):
    require(policy in ("assured", "clear"), "unknown proposal")
    for q in terms.registered(policy):
        yield q | dict(deployment="doors", source="d9", dispatch="post", lead=False)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root,
        int(sys.argv[2]),
        build(root),
        driver(),
        "inquiry",
        [q for policy in ("assured", "clear") for q in approaches(policy)],
    )
