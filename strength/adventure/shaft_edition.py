"""Derive a new clocked approach from the sealed bargain trial without editing it."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import crag_records, crag_results
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
ARENA = "adventure/ambush_turns.mjs"
SCENE = "adventure/ambush.mjs"
GUIDE = "book/book-xdmg.json"
NOTICING = "/bookData/0/data/1/entries/8/entries/5/entries/"
REFS = {
    "under-waterfall": (crag_records.A, crag_records.REFS["cave"][1]),
    "vision": ("book/book-xphb.json", "/bookData/0/data/1/entries/15/entries/2"),
    "passive": ("variantrules.json", "/variantrule/166"),
    "active": ("actions.json", "/action/37"),
    "hearing": (GUIDE, NOTICING + "4/entries/1"),
    "watch": (GUIDE, NOTICING + "2/entries/1"),
    "post": (GUIDE, "/bookData/0/data/2/entries/11/entries/4/entries/4"),
    "anchor": ("items.json", "/item/465"),
    "pouch": ("items.json", "/item/507"),
}


def references():
    return {
        k: {"ref": f"5etools-src/data/{f}#{p}", "sha256": digest(read(f, p))} for k, (f, p) in REFS.items()
    }


def section(files, key, begin, end):
    raw = files[key].decode()
    require(raw.count(begin) == 1, "first seam")
    i = raw.index(begin)
    return raw[i : raw.index(end, i + 1)]


def edition(work, base):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external edition")
    work.mkdir(exist_ok=True)
    require(base.name == crag_results.public()["program"], "different 1A parent")
    files = opened(base)
    refs = references()
    require(refs == json.loads((HERE / "shaft_sources.json").read_text()), "unreviewed source")
    data = json.loads(files["adventure/ambush-binding.json"])
    data["refs"].update(refs)
    files["adventure/ambush-binding.json"] = encode(data)
    files["adventure/shaft_rules.mjs"] = (HERE / "shaft_rules.mjs").read_bytes()
    files[SCENE] = b"import {observe,pausePlan,dropBudget} from './shaft_rules.mjs';\n" + files[SCENE]
    files[ARENA] = b"import {passage} from './shaft_rules.mjs';\n" + files[ARENA]
    install(
        files,
        SCENE,
        [
            ("  localTask('deal-hear'", (HERE / "shaft_kit.js.inc").read_text() + "  localTask('deal-hear'"),
            (
                "target:'cleric-pouch',until:ctx.now+H",
                "target:permissions.accepted&&held(striker)==='cleric'?striker:'cleric-pouch',until:ctx.now+H",
            ),
            (
                "planSpell(o,'Light'),onApply:ctx=>{light=ctx.now+H;",
                "planSpell(o,'Light'),onApply:ctx=>{light=ctx.now+H;litSteel=permissions.accepted&&held(striker)==='cleric';",
            ),
            (
                "held(i+'-torch')===i&&held(i+'-tinderbox')===i",
                "held(i+'-torch')===i&&held(i+'-tinderbox')===i&&(i!=='cleric'||held(striker)==='cleric')",
            ),
            ("direction=at(who)==='h6'?'up':'down'", "direction=staging||at(who)==='h6'?'up':'down'"),
            (
                "if(!id||!able(actor(id)))return false;",
                """if(!id||!able(actor(id)))return false;
      if(staging&&['heal','stabilize-pc'].includes(key)&&staging.below[id]?.ready)return false;""",
            ),
            ("else if(deal.shelter)pause(900);", "else if(deal.shelter&&!staging)pause(900);"),
            (
                "    function shaft(direction){",
                (HERE / "shaft_rejoin.js.inc").read_text()
                + (HERE / "shaft_plan.js.inc").read_text()
                + "    function shaft(direction){",
            ),
            (
                "if(!foot()||!mobile().length||!spellLight())return false;\n      pause(6);",
                """if(!foot()||!mobile().length||light<=s.now)return false;""",
            ),
            (
                section(files, SCENE, "    let shaftEntry=deal.path", "    if(!fight('h8'))"),
                """    const shaftEntry=true;
    const stopped=approach();
    if(stopped)return end(stopped);
""",
            ),
            (
                "if(!fight('h8'))return end(npc.interior().blocked?'mouth-open':'cave-open');",
                """if(!fight('h8'))return end(npc.interior().blocked?'mouth-open':npc.interior().separated?'split-open':'cave-open');
    if(npc.interior().rally&&!rejoin(npc.interior().rally))return end('rally-open');""",
            ),
        ],
    )
    install(
        files,
        ARENA,
        [
            ("let queueOrder=null;", "let queueOrder=null,shaftState=null;"),
            (
                "signs:soFar,marchOrder,formLine:",
                "signs:soFar,marchOrder,receive:v=>{shaftState=structuredClone(v)},formLine:",
            ),
            (
                "const queued=flank&&deal.queue;",
                """const queued=flank&&deal.queue;
    need(queued&&shaftState&&shaftState.contact===now,'missing clocked reveal');""",
            ),
            (
                section(
                    files, ARENA, "      if(!arrived.has(id)&&queued){", "      if(i===0)shieldOn=false;"
                ),
                (HERE / "shaft_join.js.inc").read_text(),
            ),
            ("flank&&!flag;", "flank&&!flag&&!shaftState.cues.aware.includes(who);"),
            ("const startInfo={room:which,", "const startInfo={watch:shaftState.cues.aware,room:which,"),
            (
                "          if(queued&&!activeEnemies().length&&arrived.size<line.length)return false;",
                """          if(arrived.size<line.length){
            const next=line.find(id=>!arrived.has(id));
            const b=shaftState.below[next],actor=day.party[ids.indexOf(next)];
            const delayed=b.gaveUp||!able(actor)||(b.due!==null&&b.due>now+180);
            if(!activeEnemies().length&&standing().length&&!b.gaveUp&&able(actor)){
              roomState.rally=line.filter(id=>!arrived.has(id)).map(id=>({id,...shaftState.below[id]}));
              witness('secure-upper',{resuming:roomState.rally});
              encounters[which].finished=true;return true;
            }
            if((!standing().length||!activeEnemies().length)&&delayed){
              witness('separation',{next,alive:!actor.dead,due:b.due,foes:activeEnemies().map(t=>t.id)});
              roomState.separated=true;return true;
            }
            if(!activeEnemies().length)return false;
          }""",
            ),
        ],
    )
    return seal(work, files)
