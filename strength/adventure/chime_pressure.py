"""The same chapter-11 exploration, reaction budget and four actual spell lists."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_baseline as original
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
NPC = original.NPC
SCENE = original.SCENE
POLICY = original.POLICY
SPELLS = {26: ("Paladin", "cha"), 101: ("Wizard", "dex"), 130: ("Bard", "dex"), 264: ("Bard", "wis")}
PLANS = {
    "plain": (0, "Polymorph", "spend"),
    "change": (5, "Polymorph", "spend"),
    "last": (5, "Polymorph", "hold"),
    "light": (5, "Faerie Fire", "spend"),
}


def edition(root, base, rule):
    parent = original.edition(root, base, rule)
    files = opened(parent)
    cfg = json.loads(files["adventure/dismantle-rules.json"])
    rules = {}
    for i, (actor, stat) in SPELLS.items():
        path = f"/spell/{i}"
        row = read("spells/spells-xphb.json", path)
        name = row["name"]
        require(
            row["savingThrow"] == [{"cha": "charisma", "dex": "dexterity", "wis": "wisdom"}[stat]]
            and row["time"] == [{"number": 1, "unit": "action"}]
            and row["components"].get("v")
            and row["range"]["distance"]["type"] == "feet",
            "changed grant",
        )
        rules[name] = {
            "actor": actor,
            "level": row["level"],
            "stat": stat,
            "concentration": bool(row["duration"][0].get("concentration")),
            "range": row["range"]["distance"]["amount"],
        }
        cfg["rules"][name] = {
            "row": row,
            "ref": {
                "path": "5etools-src/data/spells/spells-xphb.json",
                "pointer": path,
                "sourceId": "XPHB:spell/" + str(i),
                "sha256": digest(row),
            },
        }
    files["adventure/dismantle-rules.json"] = encode(cfg)
    files["adventure/outpost_gate.mjs"] = (ROOT / "strength/adventure/outpost_gate.mjs").read_bytes()
    files["adventure/tape.mjs"] = (
        (ROOT / "strength/adventure/continuity_tape.mjs").read_bytes().replace(b"reseal-turn", b"ritual-turn")
    )
    files["adventure/chime_target.mjs"] = (HERE / "chime_target.mjs").read_bytes()
    install(
        files,
        SCENE,
        [
            (
                "const spellKeys={",
                "const challenges="
                + json.dumps(rules, separators=(",", ":"))
                + ";\nconst spellKeys={...Object.fromEntries(Object.keys(challenges).map(k=>[k,k])),",
            ),
            ("keys(options,['seed','rodHolder'", "keys(options,['defense','seed','rodHolder'"),
            ("const {seed=2,rodHolder", "const {defense='spend',seed=2,rodHolder"),
            (
                "  const entry={seed,",
                "  need(['hold','spend'].includes(defense),'invalid response');\n  const entry={seed,defense,",
            ),
            (
                "vecna=createVecna({row:row('vecna'),dice,npcPolicy",
                "vecna=createVecna({row:row('vecna'),seed,rules:challenges,defense,npcPolicy",
            ),
            (
                "    return plan(encounter?1:6,'main',{spell:a.name,",
                """    const test=challenges[a.name];
    if(test)need(inTurn(id)&&id===test.actor&&vecna.inRange(id,test.range)&&pc(id).prepared.has(a.name)
      &&vecna.read().legendary>0,'no standing contest');
    return plan(encounter?1:6,'main',{spell:a.name,""",
            ),
            (
                "    if(encounter){vecna.spell(id,name,rank);return;}",
                """    if(encounter && challenges[name]){
      vecna.forceSave(id,name,rank,8+pc(id).p.pb+pc(id).p.prime);return;
    }
    if(encounter){vecna.spell(id,name,rank);return;}""",
            ),
            ("vecna:vecna.read(),rest:", "vecna:vecna.read(),tape:vecna.tape(),rest:"),
        ],
    )
    install(
        files,
        POLICY,
        [
            ("function play(s,{order,", "function play(s,{pressure,pressureSpell,order,"),
            (
                "          const {ring,strikes}=",
                (HERE / "chime_tactics.js.inc").read_text() + "          const {ring,strikes}=",
            ),
            (
                "export function expedition({order=",
                "export function expedition({pressure=0,pressureSpell='Polymorph',order=",
            ),
            ("play(scene.player,{order,", "play(scene.player,{pressure,pressureSpell,order,"),
        ],
    )
    # The original prelude uses its existing stream. Each conditional action
    # in the central room owns its dice, independent of ally omissions.
    install(
        files,
        NPC,
        [
            (
                "export function createVecna({row,dice,npcPolicy",
                "import {tape} from './tape.mjs';\nexport function createVecna({row,seed,rules,defense,npcPolicy",
            ),
            ("  let hp=row.hp.average", "  const dice=tape(seed);\n  let hp=row.hp.average"),
            ("witnessedRodHits:witnessed.get(id)", "called:5-legendary,witnessedRodHits:witnessed.get(id)"),
            ("    turn=id;reacted=false;", "    turn=id;reacted=false;dice.turn=r;dice.begin('turn',id);"),
            ("const face=dice.die(20);", "const face=dice.begin('death',id).die(20);"),
            (
                "const result=dice.die(20)+saves(id,4)",
                "const result=dice.begin('hum',id).die(20)+saves(id,4)",
            ),
            ("const raw=dice.sum(2,8);harm", "const raw=dice.begin('wound',id).sum(2,8);harm"),
            (
                "reaction('dread-counterspell',id);",
                "reaction('dread-counterspell',id);dice.begin('counter',id);",
            ),
            ("reaction('fell-rebuke',id);", "reaction('fell-rebuke',id);dice.begin('rebuke',id);"),
            ("const test=attack(dice,a.p.pb", "const test=attack(dice.begin('rod',id,i),a.p.pb"),
            (
                "    if(name==='Magic Missile'){",
                "    dice.begin('cast',id,name);\n    if(name==='Magic Missile'){",
            ),
            (
                "const result=dice.die(20)+saves(target,2)",
                "const result=dice.begin('rotten',target).die(20)+saves(target,2)",
            ),
            ("const test=attack(dice,13,armor", "const test=attack(dice.begin('blade',target,i),13,armor"),
            ("save:()=>dice.die(20)", "save:()=>dice.begin('chime',id).die(20)"),
            (
                "  function resolveChime(id,usesLeft){",
                (HERE / "chime_pressure.js.inc").read_text() + "  function resolveChime(id,usesLeft){",
            ),
            (
                "  return {io,read,observe,alive,",
                "  return {tape:dice.record,forceSave,io,read,observe,alive,",
            ),
        ],
    )
    return seal(root, files)


def questions(plan):
    pressure, spell, defense = PLANS[plan]
    return [dict(q, pressure=pressure, pressureSpell=spell, defense=defense) for q in original.questions()]


def run(root, out, n, plans):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, out))
        and 1 <= n <= 16
        and not out.exists()
        and set(plans) <= PLANS.keys(),
        "checked paths",
    )
    base = original.dismantle_edition.build(root)
    out.mkdir()
    for rule in original.RULES:
        p = edition(root, base, rule)
        for plan in plans:
            qs = questions(plan)
            lines = jobs([*NODE, str(p / "adventure/chime_target.mjs")], qs, n, 4)
            r = [json.loads(gzip.decompress(base64.b64decode(z, validate=True))) for z in lines]
            require([x["q"] for x in r] == qs, "unmatched")
            file = rule + "-" + plan
            print(file, p.name, len(r), sum(x["won"] for x in r), digest(r), flush=True)
            (out / (file + ".gz")).write_bytes(
                gzip.compress(encode({"program": p.name, "trials": r}), compresslevel=3, mtime=0)
            )
            verify_bundle(p, p.name)
    verify_bundle(base, base.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] or PLANS)
