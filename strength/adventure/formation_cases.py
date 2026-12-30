"""Recheck the actual 1E gate, 3A sorties and 3E escort/temple separately."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import (
    captive_initiative,
    mountain_positions,
    mountain_return_edition,
    ritual_escape_edition,
    steading_guide_edition,
)
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import encode

HERE = Path(__file__).parent
SOURCE = {
    "1E": (
        mountain_return_edition,
        "a57541f6a8f69f1f070b725126c25a16cff96b30a99662687e7fcfc9efba6773",
    ),
    "3A": (
        steading_guide_edition,
        "0dbc624b12620f40228569d630972971d7447f763f0d301d8202032de13ca789",
    ),
    "3E": (
        ritual_escape_edition,
        "d17ce23df4662efe3ac7bcda3b77433832899370b4d2db106c4b2e46cc70d555",
    ),
}
COMBAT = "runtime/standard/tier-adventure-days/trial/combat.mjs"
UNITS = {
    "1E": ("mountain", "rows.map(t=>[t.id,t.zone])"),
    "3A": ("steading", "activeRows.map(t=>[t.id,t.force?'march'+t.force:t.node])"),
    "3E": (
        "ritual",
        "group.map(t=>[t.id,escort?'escort':t.id.startsWith('wizard-')?'chant':t.id])",
    ),
}


def parent(root, site):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external only")
    module, code = SOURCE[site]
    built = module.build(root / site)
    require(built.name == code, "changed prior edition")
    if site == "1E":
        built = mountain_positions.revise(built, root / "transfer", code)
    return built


def adapt(root, site, source, early=False):
    files = opened(source)
    files["adventure/formation.mjs"] = (HERE / "formation.mjs").read_bytes()
    files["adventure/group-rule.json"] = encode(captive_initiative.authority())
    title, groups = UNITS[site]
    file = "adventure/" + title + "_turns.mjs"
    change(
        files,
        file,
        [
            (
                "dispatch:{sceneInitiative:true,",
                "dispatch:{sceneInitiative:true,unitNames:" + groups + ",",
            )
        ],
    )
    files[COMBAT] = (
        b"import {enterScene} from '../../../../adventure/formation.mjs';\n"
        + files[COMBAT]
    )
    change(
        files,
        COMBAT,
        [
            (
                "  const initiatives=new Map();",
                "  const agenda=enterScene(day,o.unitNames);\n  const initiatives=new Map();",
            ),
            (
                """        const face=dice.die(20);const init=e.m.initEdge==='adv'?Math.max(face,dice.die(20)):e.m.initEdge==='dis'?Math.min(face,dice.die(20)):face;
        e.order=init+(e.m.init??0)+(e.m.name==='Kas the Betrayer'?dice.die(10):0);""",
                "        e.order=agenda.roll(i,e.m,dice);",
            ),
            (
                "    let ordinal=0;",
                "    if(first)agenda.order(order);\n    let ordinal=0;",
            ),
            (
                "      yield {kind:'turn',round:r,index,ordinal:ordinal++,count:order.length};",
                "      agenda.at('turn/'+r+'/'+index);\n      yield {kind:'turn',round:r,index,ordinal:ordinal++,count:order.length};",
            ),
            (
                "    yield {kind:'round-end',round:r};",
                "    agenda.at('end/'+r);\n    yield {kind:'round-end',round:r};",
            ),
        ],
    )
    if early:
        require(site == "3E", "3E only")
        finish(files, file)
    out = root / "units"
    out.mkdir(parents=True, exist_ok=True)
    return seal(out, files)


def finish(files, file):
    # In the bound temple Rath has already handed off the ritual. His own attack
    # remains at his actual initiative, but need not be awaited to count the nine.
    text = files[file].decode()
    a = text.index("        if(boundary.kind==='round-end'){")
    b = text.index("      },after(){const events=frame.events;", a)
    chunk = text[a:b].replace("        if(boundary.kind==='round-end'){", "").rstrip()
    require(chunk.endswith("}"), "changed end of rite")
    chunk = chunk[:-1]
    change(
        files,
        file,
        [
            (
                "export const officiants=Object.freeze(stations.filter(s=>s.number!==13)",
                "export const officiants=Object.freeze(stations.filter(s=>s.id.startsWith('wizard-'))",
            ),
            (
                "    let chants=new Set(), unknown=false;",
                "    let chants=new Set(), unknown=false;const seen=new Set();",
            ),
            (
                "      r.opportunity={r:round,frame,paid:null};",
                """      if(temple&&officiants.includes(r.id)){
        requireThat(!seen.has(r.id),'wizard acted twice');seen.add(r.id);
      }
      r.opportunity={r:round,frame,paid:null};""",
            ),
            (
                text[a:b] + "      },after(){const events=frame.events;",
                """      },after(){
        const {boundary,now}=frame;
        if(temple && seen.size===officiants.length){
          seen.clear();
          """
                + chunk
                + """
        }
        const events=frame.events;""",
            ),
        ],
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for site in SOURCE:
        base = parent(root, site)
        print(
            site,
            base.name,
            adapt(root, site, base).name,
            adapt(root, site, base, True).name if site == "3E" else "-",
            flush=True,
        )
