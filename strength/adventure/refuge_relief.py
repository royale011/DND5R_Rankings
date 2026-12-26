"""At the first real wake, the original cleric alone can investigate the missing watch."""

import json
import sys
from pathlib import Path

from . import burden_sheets, rejoin
from . import refuge_trial as camp
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

PARENT = "0081136f5a16f9364bcf209b535e6af19349145d95ee2f4dd212f06ad1dadbca"


def sources():
    records = {
        "powers": [
            read("class/class-cleric.json", "/classFeature/" + str(i))
            for i in (28, 30, 33)
        ],
        "kit": [read("items.json", "/item/" + str(i)) for i in (76, 1545, 1994)],
        "spells": [
            read("spells/spells-xphb.json", "/spell/" + str(i)) for i in (86, 180, 293)
        ],
        "limit": read(
            "class/class-cleric.json", "/class/1/classTableGroups/0/rows/8/0"
        ),
        "party": {c: burden_sheets.kit(c, 9) for c in ("Cleric", "Warlock", "Wizard")},
    }
    require(
        records["limit"] == 3
        and ["Amulet", 1, 100] in records["party"]["Cleric"]["items"]
        and ["Scholar's Pack", 1, 2200] in records["party"]["Warlock"]["items"]
        and [e["name"] for e in records["powers"]]
        == ["Channel Divinity", "Turn Undead", "Sear Undead"],
        "wrong inventory",
    )
    return records


def build(root):
    folder = root / "vault" / PARENT
    if not folder.exists():
        folder = camp.build(root)
    require(folder.name == PARENT, "different opening")
    f = opened(folder)
    f["return-kit.json"] = encode(sources())
    change(
        f,
        camp.DAY,
        [
            (
                "initialItems.filter(x=>position(x.id).holder===null&&at(x.id)===at(o.actorId)&&",
                """initialItems.filter(x=>position(x.id).holder===null&&at(x.id)===at(o.actorId)&&
    (x.id!=='rebel-key'||o.actorId!=='cleric'||!full.fieldView('cleric')||full.dist('cleric','wizard')<=5)&&""",
            ),
            (
                "  const npc=new Map();",
                """  initialItems.push({id:'ward-amulet',holder:'cleric',kind:'item'},
       {id:'ink-and-pen',holder:'warlock',kind:'item'},{id:'ward-note',holder:'warlock',kind:'item'});
  const npc=new Map();""",
            ),
            (
                "  function lookout(id,quietClock=false){",
                (camp.HERE / "refuge_signal.js.inc").read_text()
                + "\n  function lookout(id,quietClock=false){",
            ),
            (
                "o.actorId==='cleric'&&at(o.actorId)==='g31-rim'?",
                "o.actorId==='cleric'&&(at(o.actorId)==='g31-rim'||at(o.actorId)==='area31'&&parts===4&&body(patient).hp<=1)?",
            ),
            (
                "    consolidate:full.consolidate,",
                "    closeRescue:full.closeRescue,consolidate:full.consolidate,",
            ),
        ],
    )
    change(
        f,
        camp.ROOM,
        [
            ("import {grid}", "import {grid,line}"),
            (
                "  function installCloud(",
                (camp.HERE / "refuge_encounter.js.inc").read_text()
                + "\n  function installCloud(",
            ),
            (
                "    installCloud(ordinary,adapters,mutation,yes,npcAction);",
                "    installCloud(ordinary,adapters,mutation,yes,npcAction);\n    newArrival(ordinary,yes);",
            ),
            (
                "  function arrived(id){",
                "  function arrived(id){\n    if(id===owner&&formation&&at(id)==='area32'&&!formation.places.has(owner))onReentry();",
            ),
            ("    fog:fieldView(id),", "    drivenOff,fog:fieldView(id),"),
            (
                "const thisApproach={issueCue,",
                "const thisApproach={closeRescue,issueCue,",
            ),
            (
                "!w.pace(id)||prone.has(id)||!formation.medic",
                "!w.pace(id)||prone.has(id)||!formation.medic&&id!==owner",
            ),
        ],
    )
    change(
        f,
        camp.POLICY,
        [
            (
                "function secureWard(p,options){",
                (camp.HERE / "refuge_return.js.inc").read_text()
                + "\nfunction secureWard(p,options){",
            ),
            (
                "  options.check('sheltered');",
                "  options.check('sheltered');\n  if(options.message&&!leaveDirections(p))return 'message not left';",
            ),
            (
                "  if(!atCourt().length)return 'await response';",
                "  if(!atCourt().length)return lookForParty(p,options);",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = camp.driver().replace(
        "proposal:{refuge:q.refuge", "proposal:{message:q.message,refuge:q.refuge"
    )
    s = s.replace(
        "const settings={refuge:",
        "const settings={message:q.message,censure:q.censure,refuge:",
    )
    s = s.replace(
        " return {q,stored,",
        """ const helpLog=r.history.filter(e=>e.kind.startsWith('relief-')||e.kind==='self-cure'||e.kind==='healing');
 const relief={log:helpLog,channel:day.referee.body('cleric').channel,events:r.damage.filter(h=>h.at>=14460&&h.at<14850)};
 return {q,relief,stored,""",
    )
    require("relief,stored" in s and "censure:q.censure" in s, "missing rescue")
    return s


def cases(root, inputs):
    for q in camp.cases(inputs):
        if q["refuge"] != "lab":
            continue
        old = json.loads((root / "refuge" / (digest(q) + ".json")).read_bytes())
        if old["stop"] != "await response":
            continue
        for note, channel in ((False, False), (True, False), (True, True)):
            yield q | {"message": note, "censure": channel}


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root,
        int(sys.argv[2]),
        p,
        driver(),
        "relief",
        list(cases(root, rejoin.frozen())),
    )
