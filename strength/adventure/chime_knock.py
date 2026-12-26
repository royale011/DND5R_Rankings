"""Nonlethal rod finish under 2024. Never grant resistance failure, an item or a slot."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_confirm as check
from . import chime_pressure as suite
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

NPC = suite.NPC
SCENE = suite.SCENE
POLICY = suite.POLICY
# plan: announced cover duration, pre-cast, rays, last-resistance policy.
PLANS = {
    "ring": (0, False, False, False),
    "rays": (0, False, True, False),
    "wait": (3, False, True, False),
    "foresight": (0, True, True, False),
    "guarded": (3, True, True, False),
    "prompt": (3, True, False, False),
    "refusal": (3, True, True, True),
}


def edition(root, base, rule):
    src = suite.edition(root, base, rule)
    files = opened(src)
    config = json.loads(files["adventure/dismantle-rules.json"])
    ref = read("spells/spells-xphb.json", "/spell/152")
    require(ref["name"] == "Foresight" and ref["time"] == [{"number": 1, "unit": "minute"}], "forecast")
    config["rules"]["Foresight"] = {
        "row": ref,
        "ref": {
            "sourceId": "5etools-src/data/spells/spells-xphb.json#/spell/152",
            "pointer": "/spell/152",
            "sha256": digest(ref),
        },
    }
    files["adventure/dismantle-rules.json"] = encode(config)
    install(
        files,
        SCENE,
        [
            ("const spellKeys={", "const spellKeys={Foresight:'Foresight',"),
            ("['defense','seed'", "['decline','defense','seed'"),
            ("const {defense='spend',seed=", "const {decline=false,defense='spend',seed="),
            (
                "  let session, party,",
                "  let foresightEnd=null;\n  const foreseen=id=>id==='Paladin'&&foresightEnd!==null&&clock()<foresightEnd;\n  let session, party,",
            ),
            (
                "row:row('vecna'),seed,rules:challenges,",
                "row:row('vecna'),seed,decline,foreseen,rules:challenges,",
            ),
            (
                "const initiative=id=>id==='Vecna'?Math.floor((row('vecna').dex-10)/2):pc(id).p.stat[1];",
                "const initiative=id=>id==='Vecna'?Math.floor((row('vecna').dex-10)/2):pc(id).p.stat[1]+(foreseen(id)?5:0);",
            ),
            (
                "const order=[...ids,'Vecna'].sort((a,b)=>initiative(b)-initiative(a));",
                "const order=[...ids,'Vecna'];",
            ),
            (
                "    const {slot}=ctx.attempt, index=slot%order.length",
                """    if(ctx.attempt.slot===0)order.sort((a,b)=>initiative(b)-initiative(a));
    const {slot}=ctx.attempt, index=slot%order.length""",
            ),
            (
                "  const allowedSpell=",
                """  add('forecast','magic',{fields:['grant'],check:(id,a)=>{
    need(!encounter && id==='Bard' && !foresightEnd && fit() && broken.size===3 && allAt(grasp)
      && pc(id).prepared.has('Foresight') && hands(id)<2,'cast on the willing wielder before descent');
    return plan(60,'exclusive',{spell:'Foresight',grantId:a.grant,route:'slot',rank:9},'start');
  },apply:ctx=>{
    need(ctx.paid && clock()===ctx.startedAt+60,'unpaid preparation');
    pc('Bard').slotTurn=false;foresightEnd=clock()+28800;
    note('foresight-paid',{until:foresightEnd,target:'Paladin'});
  }});
  const allowedSpell=""",
            ),
            (
                "see(id)&&vecna.alive()&&name!=='Hypnotic Pattern'",
                "see(id)&&vecna.alive()&&!['Foresight','Hypnotic Pattern'].includes(name)",
            ),
        ],
    )
    install(
        files,
        NPC,
        [
            ("{row,seed,rules,defense,", "{row,seed,decline,foreseen,rules,defense,"),
            ("  let hp=row.hp.average", "  let asleep=false;\n  let hp=row.hp.average"),
            ("  const read=()=>({hp,", "  const read=()=>({asleep,hp,"),
            ("=>({called:5-legendary,", "=>({asleep,called:5-legendary,"),
            ("const available=()=>alive()&&", "const available=()=>alive()&&!asleep&&"),
            ("    if(!confronted||!alive())return;", "    if(!confronted||!alive()||asleep)return;"),
            (
                "    hp=Math.max(0,hp-damage.reduce((sum,p)=>sum+p.applied,0));",
                """    const amount=damage.reduce((sum,p)=>sum+p.applied,0);
    const knock=before>0 && amount>=before && name==='Rod of Seven Parts' && range(id)<=5;
    hp=knock?1:Math.max(0,before-amount);
    if(knock){
      asleep=true;incapacitated=true;
      note('knocked-out',{id,before,amount,round,turn,hp,shortRestSeconds:3600});
    }""",
            ),
            ("i<swings&&alive()&&a.hp>0", "i<swings&&alive()&&!asleep&&a.hp>0"),
            (
                "  function beginTurn(id,r){",
                """  function check20(roller,id) {
    const first=roller.die(20);
    return foreseen(id)?Math.max(first,roller.die(20)):first;
  }
  function beginTurn(id,r){""",
            ),
            ("dice.begin('death',id).die(20)", "check20(dice.begin('death',id),id)"),
            ("dice.begin('hum',id).die(20)", "check20(dice.begin('hum',id),id)"),
            ("const result=dice.die(20)+saves(id,2)", "const result=check20(dice,id)+saves(id,2)"),
            ("dice.begin('rotten',target).die(20)", "check20(dice.begin('rotten',target),target)"),
            ("13,armor(target)), n=test.critical?", "13,armor(target),foreseen(target)), n=test.critical?"),
            (
                "function attack(dice,bonus,ac,disadvantage=false){",
                "function attack(dice,bonus,ac,disadvantage=false,advantage=false){",
            ),
            (
                "if(disadvantage)faces.push(dice.die(20));\n  const face=Math.min(...faces);",
                "if(disadvantage!==advantage)faces.push(dice.die(20));\n  const face=advantage&&!disadvantage?Math.max(...faces):Math.min(...faces);",
            ),
            ("+rodAttackBonus,acOf(row));", "+rodAttackBonus,acOf(row),false,foreseen(id));"),
            (
                "    const previous=legendary;",
                """    if(!asleep||hp!==1||name!=='Disintegrate'||conf.stat!=='dex')throw Error('requires a real knockout');
    const previous=legendary;""",
            ),
            ("const die=dice.begin('save',id,name).die(20);", "const die=null;"),
            ("const failed=die+bonus<playerDC;", "const failed=true;"),
            (
                "const tolerate=name==='Disintegrate' && defense==='hold' && legendary===1 && hp>40+6*rays;",
                "const tolerate=decline&&legendary===1;",
            ),
            (
                "    incapacitated=result.outcome==='temporary-exile';\n    banished=incapacitated||result.outcome==='ritual-ended';",
                """    incapacitated=asleep||result.outcome==='temporary-exile';
    banished=result.outcome==='temporary-exile'||result.outcome==='ritual-ended';""",
            ),
        ],
    )
    body = files[POLICY].decode()
    cut = body[
        body.index("        if(target){") : body.index("        if(tryAction(s,id,'pass'))continue;\n      }")
    ]
    install(
        files,
        POLICY,
        [
            ("function play(s,{pressure,", "function play(s,{forecast,delay,rays,pressure,"),
            (
                "export function expedition({pressure=",
                "export function expedition({forecast=false,delay=0,rays=true,pressure=",
            ),
            ("play(scene.player,{pressure,", "play(scene.player,{forecast,delay,rays,pressure,"),
            (
                "  if(!tryAction(s,anchor,'descend'))",
                """  if(forecast){
    const did=s.view('Bard').knownSpells.filter(x=>x.name==='Foresight')
       .some(x=>tryAction(s,'Bard','forecast',{grant:x.grant}));
    if(!did)return 'preparation-unavailable';
  }
  if(!tryAction(s,anchor,'descend'))""",
            ),
            ("  while(s.turn().round<maxRounds", "  let confirmedRays=0;\n  while(s.turn().round<maxRounds"),
            (
                "location==='A2-ruby'&&!(holdBack&&id===chime)",
                "location==='A2-ruby'&&(!['Wizard','Rogue'].includes(id)||s.turn().round>=delay)&&!(holdBack&&id===chime)",
            ),
            (
                cut,
                """        if(target){
          // The party sees the creature fall. No HP, save result, pool
          // balance or advice from the referee enters this policy.
          if(target.asleep){
            if(id==='Wizard'&&rays&&confirmedRays<5){
              const rank=[6,7,8,9].find(j=>v.own.state.slots[j-1]);
              if(rank&&cast(s,id,'Disintegrate',rank)){confirmedRays++;continue;}
            }
            if((!rays||confirmedRays===5)&&v.chime>0&&tryAction(s,id,'chime'))return 'chime-cast';
          }else if(id===rod&&tryAction(s,id,'rod-attack',{strikes:2}))continue;
        }
""",
            ),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            (
                "  b.ops=",
                """  b.sleep=r.report.notes.find(v=>v.kind==='knocked-out')??null;
  b.watched=r.report.notes.find(v=>v.kind==='foresight-paid')??null;
  b.harms=r.report.notes.filter(v=>['afterthought','rotten-fate','fell-rebuke','rod-attack'].includes(v.kind))
    .map(v=>[v.at,v.kind,v.target??v.id,v.hit??null]);
  b.ops=""",
            )
        ],
    )
    return seal(root, files)


def questions(k):
    delay, forecast, rays, decline = PLANS[k]
    return [
        dict(q, delay=delay, forecast=forecast, rays=rays, decline=decline, maxRounds=24)
        for q in check.questions("plain")
        if q["tableMode"] == "blind"
    ]


def run(root, out, n, keys):
    require(
        1 <= n <= 16
        and all(not x.resolve().is_relative_to(ROOT.resolve()) for x in (root, out))
        and set(keys) <= PLANS.keys(),
        "external folders",
    )
    out.mkdir()
    base = suite.original.dismantle_edition.build(root)
    for rule in suite.original.RULES:
        p = edition(root, base, rule)
        for k in keys:
            qs = questions(k)
            lines = jobs([*NODE, str(p / "adventure/chime_target.mjs")], qs, n, 4)
            a = [json.loads(gzip.decompress(base64.b64decode(v, validate=True))) for v in lines]
            require([v["q"] for v in a] == qs, "different case")
            tag = rule + "-" + k
            print(
                tag, len(a), sum(bool(v["sleep"]) for v in a), sum(v["won"] for v in a), digest(a), flush=True
            )
            (out / (tag + ".gz")).write_bytes(
                gzip.compress(encode({"program": p.name, "trials": a}), mtime=0)
            )
            verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:] or list(PLANS))
