"""Add the real rogue's 11c class damage without changing either roster or the original bundle."""

import json

from . import aftermath_edition as edition
from . import workshop_rules as source
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode

DOC = "class/class-rogue.json"
PINS = {
    "/class/1": "7694ca88a1c2c71c9bbcb3c79b1a96d266765cb4a2229fd07aa2df6a76d5a078",
    "/classFeature/24": "409139985f008cc1dfc0ad9dbc8f567eb6b473742085035e8906313f54f33ff7",
}


def feature():
    raw = (ROOT / "5etools-src/data" / DOC).read_bytes()
    require(sha(raw) == source.DOCS[DOC], "different class file")
    book = json.loads(raw)
    for ptr, h in PINS.items():
        require(digest(source.at(book, ptr)) == h, "different feature")
    rows = book["class"][1]["classTableGroups"][0]["rows"]
    dice = rows[16][0]["toRoll"]
    require(dice == [{"number": 9, "faces": 6}], "different Rogue table")
    return {
        "document": source.DOCS[DOC],
        "path": "5etools-src/data/" + DOC,
        "objects": PINS,
        "dice": dice[0]["number"],
    }


def apply(folder):
    files = edition.files(folder)
    settings = json.loads(files["workshop.json"])
    require(
        settings["picks"][3] == "Rogue:17:0:0:0:0"
        and "F|XPHB" in settings["rules"]["Dagger"]["row"]["property"],
        "unexpected actor or resource",
    )
    files["passage_rogue.mjs"] = (HERE / "passage_rogue.mjs").read_bytes()
    files["passage.json"] = encode(feature())
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "import {openWorkshop,roster}",
                "import {feature} from './passage_rogue.mjs';\nimport {openWorkshop,roster}",
            ),
            (
                "new Set(lockedPassages),shellStartFeet)",
                "new Set(lockedPassages),shellStartFeet,options.seed??1)",
            ),
            (
                "function continuation(c,order,index,locked,shellStartFeet){",
                """function continuation(c,order,index,locked,shellStartFeet,seed){
  const source=JSON.parse(bytes('passage.json'));
  const bonus=feature(seed,source.dice);""",
            ),
            (
                "const a=actor(ctx.actorId),w=world(),adv=bodyProne||w.body.unconscious||w.body.control?.kind==='restrained';",
                """const a=actor(ctx.actorId),w=world();
        const down=prone.has(ctx.actorId), strong=!!(bodyProne||w.body.unconscious||w.body.control?.kind==='restrained');
        const adv=strong&&!down,disadvantage=down&&!strong;""",
            ),
            (
                "length:adv?2:1},()=>dice.die(20)),face=Math.max(...faces);",
                "length:adv||disadvantage?2:1},()=>dice.die(20)),face=disadvantage?Math.min(...faces):Math.max(...faces);",
            ),
            (
                "const damage=hit?dice.sum(critical?2:1,4)+mod:0;",
                """const baseDamage=hit?dice.sum(critical?2:1,4)+mod:0;
        const allies=c.roster.filter(x=>x!==ctx.actorId&&at(x)==='11c'&&able(x));
        const extra=bonus({round,rogue:ctx.actorId==='rogue'&&a.p.cls==='Rogue'&&a.p.level===17,
          finesse:rule('Dagger').property.includes('F|XPHB'),hit,advantage:adv,disadvantage,ally:allies.length>0,critical});
        const damage=baseDamage+extra.reduce((s,x)=>s+x,0);
        logAt('vessel-test',{id:ctx.actorId,room:at(ctx.actorId),stage:w.spirit,asleep:w.body.unconscious,
          prone:bodyProne,down,allies,adv,disadvantage,faces,face,mod,total,hit,critical,baseDamage,extra,damage,
          hp:w.body.hp,after:Math.max(0,w.body.hp-damage),action:ctx.actionId});""",
            ),
        ],
    )
    return edition.seal(folder.parent, files)
