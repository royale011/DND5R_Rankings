"""Trace the price of replacing a failed conversation using area 32's libraries."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import handoff_door, terms, truce_relief
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
SHELVES = ("west-alcove", "east-alcove", "elsewhere")
DOORS = (
    "adventure/adventure-tftyp-dit.json",
    "/adventureData/0/data/1/entries/5/entries/4/entries/5/entries/4",
)


def files_at(parent):
    require(parent.name == truce_relief.PARENT, "wrong version")
    files = opened(parent)
    card = json.loads(files["doomvault.json"])
    doors = read(*DOORS)
    require(
        doors["name"] == "Normal Doors"
        and "Each of these two rooms is a library."
        in str(card["rules"]["area32"]["row"]),
        "different room",
    )
    card["rules"]["Ordinary Doors"] = dict(
        row=doors, ref="5etools-src/data/" + "#".join(DOORS), sha256=digest(doors)
    )
    files["doomvault.json"] = encode(card)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  const keys=[];",
                """  // Same court. Two generic alcoves. Modelled costs, not measured grid distances.
  loc('west-alcove','32',B,[40,20,0]);loc('east-alcove','32',B,[40,-20,0]);
  link('post32','west-alcove',20);link('post32','east-alcove',20);
  const keys=[];""",
            ),
            (
                "    hazard:area(id)",
                """    undisturbed:area(id)==='32'&&guardsIn('32').length===0&&
       [...armedCells.keys()].every(g=>body(g).dead),
    hazard:area(id)""",
            ),
            (
                "e.feet<=body(id).speed&&!e.to.includes('field')",
                "e.feet<=body(id).speed&&!e.to.endsWith('-alcove')&&!e.to.includes('field')",
            ),
        ],
    )
    change(
        files,
        "doomvault.mjs",
        [
            (
                "    stepCost(o.actorId,full?.walkCost(e)??e.feet)<=moveBudget(o.actorId)",
                "    (!e.to.endsWith('-alcove')||openedShelves.has(e.to))&&stepCost(o.actorId,full?.walkCost(e)??e.feet)<=moveBudget(o.actorId)",
            ),
            (
                "        const selected=allocations[target].filter",
                """        // In this sensitivity study, sources know two items on a subject.
        // Kelson supplies the next pair in book order if no prior bargain was made.
        const pool=target==='kelson'&&proposal.books&&!loreRevealed.has('vault1')?['vault1','vault2']:allocations[target];
        const selected=pool.filter""",
            ),
            (
                "allocations[target].indexOf(prior)<allocations[target].indexOf(id)&&allocations[target].includes(prior)",
                "pool.indexOf(prior)<pool.indexOf(id)&&pool.includes(prior)",
            ),
            (
                "  ordinary('walk',REF",
                (HERE / "truce_shelf.js.inc").read_text() + "  ordinary('walk',REF",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "  // Enter with the wizard",
                """  let lastCourtHostile=false;
  // Enter with the wizard""",
            ),
            (
                "    if(v.visible.at==='area32')return v.attempts.find(is('walk',{to:'area31'}))??null;",
                """    if(v.visible.at==='area32'){
      lastCourtHostile=v.visible.enemies.some(e=>!e.down);
      return v.attempts.find(is('walk',{to:'area31'}))??null;
    }""",
            ),
            ("  if(!told)return 'no bargain';", ""),
            (
                "  if(!march(p,['area31','g31-rim'])){",
                (HERE / "truce_visit.js.inc").read_text()
                + "  if(!march(p,['area31','g31-rim'])){",
            ),
        ],
    )
    return files


def build(root):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    return seal(root / "vault", files_at(terms.build(root)))


def driver():
    s = terms.driver()
    require(
        s.count("proposal:{strict:") == 1
        and s.count("return {q,decision,activity,") == 1,
        "changed driver",
    )
    return s.replace("proposal:{strict:", "proposal:{books:q.books,strict:").replace(
        "return {q,decision,activity,",
        """const books=r.history.filter(e=>['shelf-found','examined-shelf'].includes(e.kind));
 const trail32=audit.filter(e=>e.type==='completion'&&e.actorId==='wizard'&&e.at>=terms[0][0]&&['walk','dash','check-quarter','consult-books'].includes(e.adapterId))
     .map(e=>[e.at,e.adapterId,e.declaration.to??e.declaration.room??null]);
 return {q,books,trail32,decision,activity,""",
    )


def cases(root):
    # Probe every "no bargain" stop, whether or not there was a roll. The policy
    # is the same for every source layout and has no access to the layout name.
    for mode in ("assured", "clear"):
        for q in terms.registered(mode):
            old = json.loads((root / "terms" / (digest(q) + ".json")).read_bytes())
            require(
                old["q"] == q
                and old["code"] == truce_relief.PARENT
                and old["driver"] == digest(terms.driver()),
                "unknown parent",
            )
            if old["stop"] == "no bargain":
                for n in SHELVES:
                    yield q | dict(books=n)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    handoff_door.execute(
        root, int(sys.argv[2]), build(root), driver(), "shelf", cases(root)
    )
