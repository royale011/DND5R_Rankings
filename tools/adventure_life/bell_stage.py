"""Same sealed Chapter 11 as the ordinary replacement in place of the Bard.
Keep the slot addresses fixed, bind every grant to its actual owner."""

import json
import os
import sys
from pathlib import Path

from history_forms import BASE, LIFE

from strength.adventure import burden_sheets, monster_editions, party_edition
from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.validation import digest, encode
from strength.function.core import packed

folder = Path(os.environ["PHASE"])
here = Path(__file__).parent


def readjson(file):
    return json.loads(file.read_bytes())


def build(out, mode, review=True):
    parents = readjson(folder / "bell/base.json")
    src = folder / "bell" / parents["Bard-" + mode]
    files = opened(src)
    plan = readjson(folder / "forms.json")
    recent = opened(Path(os.environ["LC"]) / "bound" / plan["edition"])
    a = json.loads(files["packet.json"])
    b = json.loads(recent["packet.json"])
    assert a["world"] == b["world"]
    assert (
        a["index"]["spells"] == b["index"]["spells"][:-1]
        and a["index"]["features"] == b["index"]["features"]
    )
    assert a["legacyTree"] == b["legacyTree"]
    a["index"] = b["index"]
    narrow = {
        item["old"]["ordinary"]["key"]: item["id"]
        for group in plan["groups"].values()
        for item in group
    }
    classes = {v["identity"] for v in a["selections"].values()}
    require(classes == {"Paladin", "Rogue", "Bard", "Wizard"}, "old roster")
    for key in narrow:
        sel = b["selections"][key]
        require(sel["level"] == 20 and sel["identity"] in (BASE, LIFE), "identity")
        a["selections"][key] = sel
    merged = {}
    for r in a["sources"] + b["sources"]:
        k = r["path"], r["sourceId"], r["pointer"]
        require(merged.setdefault(k, r)["sha256"] == r["sha256"], "changed source")
    a["sources"] = list(merged.values())
    a["lineage"] = [src.name, plan["edition"]]
    files["packet.json"] = packed(a).encode()
    io = "adventure/native_payments.mjs"
    files[io] = party_edition._subclass_payments(files[io], a["selections"])
    dk = monster_editions.ordinary("Death Knight", "XMM", source="MM", variant=False)
    unsigned = json.loads(files["adventure/dismantle-rules.json"])
    evidence = unsigned["rules"]
    old = evidence["death-knight"]
    require(
        old["row"]
        == monster_editions.ordinary("Death Knight", "MM", source="MM", variant=False),
        "altered Death Knight",
    )
    q = read(
        "adventure/adventure-veor.json", "/adventureData/0/data/11/entries/6/entries"
    )
    require(
        "use the {@creature death knight} stat block" in q[9]
        and "incapacitated" in q[10]["entries"][0],
        "special stats",
    )
    n = next(
        i
        for i, r in enumerate(read("bestiary/bestiary-xmm.json", "/monster"))
        if r["name"] == dk["name"]
    )
    require(
        dk["hp"]["average"] == 199
        and dk["ac"] == [20]
        and "stunned" not in dk["conditionImmune"]
        and dk["trait"][0]["name"] == "Legendary Resistance (3/Day)"
        and len(dk["legendary"]) == 3
        and dk["cr"] == "17",
        "new monster",
    )

    def source(v, k, index):
        result = party_edition.source_ref(
            f"5etools-src/data/{k}.json",
            index,
            dict(name=v["name"], source=v["source"]),
        )
        require(party_edition.read_ref(result) == v, "not this printing")
        return dict(ref=result, row=v)

    evidence["night-original"] = old
    evidence["death-knight"] = source(dk, "bestiary/bestiary-xmm", "/monster/" + str(n))
    bind = {
        "stun": "Power Word Stun",
        "restoration": "Heal",
        "healing": "Healing Word",
        "fortify": "Power Word Fortify",
        "blessing": "Bless",
        "mass": "Mass Heal",
        "smite": "Divine Smite",
        "shield-spell": "Shield",
        "cure": "Cure Wounds",
        "ward": "Death Ward",
        "assist": "Aid",
    }
    for i, z in enumerate(read("spells/spells-xphb.json", "/spell")):
        for key, name in bind.items():
            if z["name"] == name:
                evidence[key] = source(z, "spells/spells-xphb", "/spell/" + str(i))
    require(set(bind) <= set(evidence), "lost a rule")
    chapter = read(
        "adventure/adventure-veor.json",
        "/adventureData/0/data/11/entries/4/entries/1/entries/3/entries",
    )
    require(
        chapter[1]["items"][1] == "Expend a spell slot of 7th level or higher",
        "not a free spell",
    )
    files["adventure/dismantle-rules.json"] = encode(unsigned)
    member = burden_sheets.kit("Cleric", 20, "cache")
    require(
        ["Amulet", 1, 100] in member["items"] and member["baseAC"] == 18, "holy kit"
    )
    [feat] = [
        q
        for q in read("class/class-paladin.json", "/classFeature")
        if q["name"] == "Paladin's Smite" and q["source"] == "XPHB"
    ]
    require("without expending" in str(feat), "free smite")
    files["adventure/visit.json"] = encode(
        dict(
            smite=digest(feat),
            hand=narrow,
            chapter=digest(q),
            terms=digest(chapter),
            cleric=member,
            previous=src.name,
            source=plan["edition"],
            mode=mode,
        )
    )
    install(
        files,
        "adventure/party_source.mjs",
        [
            (
                "export function openParty(",
                "const stable=loadEdition();\nexport function openParty(",
            ),
            ("const E=loadEdition(),", "const E=stable,"),
        ],
    )
    install(
        files,
        "adventure/dismantle.mjs",
        [
            (
                "  keys(options,['strategy'",
                """  const {seatPick,behind,ruler='square',edition,contactPlan, ...normal}=options;
  const optionsNow=read('./visit.json');
  const visitor=seatPick!=='Ref:20:0:0:0:0';
  need((!visitor||Object.hasOwn(optionsNow.hand,seatPick))&&[0,1].includes(behind)&&['original','updated'].includes(edition)&&['direct','release'].includes(contactPlan),'not an admitted member');
  need(visitor||!behind,'unbound class authority');
  need(['square','alternating'].includes(ruler),'invalid grid');
  const tags={mode:optionsNow.mode,seatPick,behind,edition,contactPlan,ruler};
  keys(normal,['strategy'""",
            ),
            (
                "  const armor=id=>pc(id).p.cls==='Ref'?",
                "  const armor=id=>pc(id).p.cls==='Cleric'?optionsNow.cleric.baseAC:pc(id).p.cls==='Ref'?",
            ),
            (
                "pick:id==='Bard'?'Ref:20:0:0:0:0':picks[i],",
                "pick:id==='Bard'?seatPick:picks[i],...(id==='Bard'&&visitor?{interventionHistory:{remainingLongRests:behind,evidence:'controlled Sigil opening'}}:{}),",
            ),
            (
                "    if(i===2)return !!pattern",
                "    if(i===2&&windowResult)return windowResult.obtained;\n    if(i===2)return !!pattern",
            ),
            (
                "  add('watch-arekanz',",
                (here / "bell_turns.inc").read_text() + "\n  add('watch-arekanz',",
            ),
            (
                "const dk=row('death-knight'), faces=",
                "const dk=row('night-original'), faces=",
            ),
            (
                "const ids=picks.map",
                "import {face as balconyFace} from './outpost_gate.mjs';\nconst ids=picks.map",
            ),
            (
                "return plan(6);\n  },resolve:({actorId:id})=>readySecret",
                """if(i===2&&windowResult?.window){const e=windowResult.window;need(id===e.touch&&clock()===e.contactAt,'touch turn');return plan(1);}
    return plan(6);
  },resolve:({actorId:id})=>readySecret""",
            ),
            (
                "    return plan(6,'main',a.payment);",
                """    if(pnum(id)===2&&windowResult?.window){
      const e=windowResult.window;
      need(id===e.payer&&clock()===e.payAt&&clock()+1<=e.deadline,'payment turn');
      return plan(1,'main',a.payment);
    }
    return plan(6,'main',a.payment);""",
            ),
            (
                "const player=Object.freeze({collect,",
                "const player=Object.freeze({collect,resolveBalcony,",
            ),
            (
                "return structuredClone({parent,entry,at,won,",
                "return structuredClone({parent,entry,at,won,tags,windowResult,",
            ),
        ],
    )
    install(
        files,
        "adventure/dismantle.mjs",
        [
            (
                "const combatActions=['rod-attack',",
                "const combatActions=['bandage','touch-ally','rod-attack',",
            ),
            (
                "  add('pass','initiative',",
                (here / "bell_healing.inc").read_text()
                + "\n  add('pass','initiative',",
            ),
            (
                "const player=Object.freeze({collect,",
                "const player=Object.freeze({care:recoveryChoice,touchAlly,collect,",
            ),
            (
                "  add('pass','initiative',",
                (here / "bell_hands.inc").read_text() + "\n  add('pass','initiative',",
            ),
            (
                "    vecna.beginTurn(id,encounter.round);",
                "    if(id!=='Vecna')pc(id).bonus=true;\n    const offset=notes.length;\n    vecna.beginTurn(id,encounter.round);\n    if(id!=='Vecna')reportRelief(id,offset);",
            ),
            (
                """  function recoverShort(id){
    const {recovery}=party.rests.finish(id);
    need(party.rests.apply(recovery).status==='applied','native rest not applied');
  }""",
                (here / "bell_rest.inc").read_text(),
            ),
        ],
    )
    if review:
        # At most one renewed treatment decision per witnessed patient turn.
        # No hidden save outcome enters a decision about an unconscious ally.
        install(
            files,
            "adventure/dismantle.mjs",
            [
                (
                    "  function reportRelief(id,offset){",
                    """  function reportRelief(id,offset){
    if(noReturn.has(id)&&central.has(id)&&!pc(id).dead&&pc(id).hp===0&&ids.some(k=>k!==id&&see(k)&&able(k))){
      noReturn.delete(id);
      note('review-at-turn',{id,hp:0,round:encounter.round});
      return;
    }""",
                )
            ],
        )
    install(
        files,
        "adventure/dismantle_combat.mjs",
        [
            (
                "  return {depth:id=>",
                """  return {opposes:counterspell,barred:id=>entropic.has(id),healRoll:(id,n)=>dice.begin('recovery',id).sum(n,8),depth:id=>""",
            )
        ],
    )
    install(
        files,
        io,
        [
            (
                "rule.count??dice.sum(rule.dice.number,rule.dice.faces)",
                "rule.count??dice.ownedDuration(id,rule.dice.number,rule.dice.faces)",
            )
        ],
    )
    install(
        files,
        "adventure/dismantle.mjs",
        [
            (
                "  const pnum=id=>",
                """  dice.ownedDuration=(id,n,sides)=>{
    need(id==='Bard'&&visitor&&n===2&&sides===4,'unbound duration');
    const rolls=[0,1].map(j=>balconyFace(seed,4,'4E',id,'intervention-cost',j));
    note('long-cooldown',{id,rolls});return rolls[0]+rolls[1];
  };
  const pnum=id=>""",
            )
        ],
    )
    policy = "adventure/dismantle_policy.mjs"
    s = files[policy].decode()
    start = s.index("      let reached=false;")
    end = s.index("    }else{", start)
    via = s[start:end]
    s = s.replace(
        "          if(target.asleep){",
        """          const patient=s.touchAlly(id);
          if(patient)run(s,id,'touch-ally',{recipient:patient});
          if(!target.asleep || !v.chime){
             const care=s.care(id);
             if(care){run(s,id,'bandage',{care});continue;}
          }
          if(target.asleep){""",
    )
    files[policy] = s.replace(
        via,
        """      const answer=s.resolveBalcony();
      if(!answer.old){
          if(answer.halt)return 'balcony-unresolved';
          if(answer.touch){
             s.advance(answer.contactAt);
             if(!tryAction(s,answer.touch,'touch'))return 'crown-not-touched';
             s.advance(answer.payAt);
             const id=answer.payer;
             const paid=id===rod?tryAction(s,id,'dismantle',{payment:'rod-charge'}):
               [7,8,9].some(rank=>tryAction(s,id,'dismantle',{payment:'eligible-slot',rank}));
             if(!paid)return 'balcony-payment-unresolved';
             travel('return-'+i);
             if(k===0&&rest)travel('short-rest');
             continue;
          }
          if(!tryAction(s,toucher,'touch'))return 'crown-not-touched';
      }else{
"""
        + via
        + "      }\n",
    ).encode()
    install(
        files,
        policy,
        [
            (
                "    const slot=()=>['Wizard','Bard'].some(id=>[7,8,9].some(rank=>tryAction(s,id,'dismantle',{payment:'eligible-slot',rank})));",
                """    const slot=()=>[7,8,9].some(rank=>['Wizard','Bard'].some(id=>tryAction(s,id,'dismantle',{payment:'eligible-slot',rank})));""",
            )
        ],
    )
    install(
        files,
        "adventure/chime_base.mjs",
        [
            (
                "if(!process.argv[1].endsWith('chime_target.mjs'))",
                "if(process.argv[1].endsWith('chime_base.mjs'))",
            )
        ],
    )
    files["adventure/field_run.mjs"] = (here / "bell_roll.mjs").read_bytes()
    if review:
        install(
            files,
            "adventure/field_run.mjs",
            [("'observed-no-recovery'", "'observed-no-recovery','review-at-turn'")],
        )
    return seal(out, files)


if __name__ == "__main__":
    path = folder / sys.argv[1]
    path.mkdir()
    data = {}
    for mode in ("chapter", "strict"):
        require(sys.argv[2:] in ([], ["report-only"]), "invalid recovery mode")
        prog = build(path, mode, sys.argv[2:] != ["report-only"])
        data[mode] = prog.name
        print(mode, prog.name, flush=True)
    (path / "made.json").write_bytes(encode(data))
