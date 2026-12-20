"""Use the same seat identifier but bind the approved, unclassed actor from the road onwards."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from strength.storage import ROOT

from . import aftermath_edition as role
from . import burden_sheets as sheets
from . import crag_runs as sim
from . import seagrow_rescue, shaft_runs
from . import shaft_edition as source
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PINS = {
    1: (
        "bdd5f1832540c5d6efc7df1317f93b5a4cf5016ad0c74cf1398c9724f16fb025",
        "a886c636b6bbbfccfa89c626c4182b3ee44b46b0b4d40e2edceed7d03b13172a",
    ),
    2: seagrow_rescue.SEAT,
}
TRIALS = ("shelf", "grip", "press", "tandem", "quiet", "glow", "scout", "warning", "captives")
PACKET = "adventure/ambush-binding.json"


def edition(work, base, level):
    require(level in (1, 2) and not work.resolve().is_relative_to(ROOT.resolve()), "unbound level")
    work.mkdir(exist_ok=True)
    files = opened(base)
    bind = json.loads(files[PACKET])
    with patch.dict(role.PINS, PINS):
        pick, sel, _ = role.ordinary(files, level, slot="wizard")
    gear = sheets.kit("Ref", level)
    stats = sel["profile"]
    require(
        stats["hp"] == 6 * level + 2
        and stats["ac"] == gear["baseAC"] == 16
        and gear["armor"] == "Scale Mail"
        and gear["load100"] == 11266
        and stats["speed"] == 30
        and not stats["trained"]
        and not stats["known"],
        "unreviewed control",
    )
    names = [*sheets.KIT["Ref"], "Traveler's Clothes"]
    for name in names:
        item = sheets.item(name)
        bind["refs"][name] = {"ref": item["ref"], "sha256": item["hash"]}
        bind["gear"][name] = {
            "sourceRef": item["ref"],
            "cp": item["cp"],
            "name": name,
            "lb": item["hundredths"] / 100,
        }
    seat = bind["picks"][str(level)]
    old = bind["qualified"].pop(seat[0])
    seat[0] = pick
    bind["qualified"][pick] = {
        "profileRef": sel["sourceId"],
        "profileSha256": digest(stats),
        "armor": gear["armor"],
        "shield": False,
        "bookRef": None,
        "classRefs": [],
        "originRefs": [],
        "types": old["types"],
        "modifiers": [],
    }
    bind["ordinaryKit"] = gear
    files[PACKET] = encode(bind)
    install(
        files,
        source.SCENE,
        [
            (
                "  need(deal&&deal.seed===seed,",
                f"  need(level==={level},'wrong level');\n  deal??={{seed,equip:true}};\n  need(deal&&deal.seed===seed,",
            ),
            ("policy='refuse',returnMode='litter'", "policy='refuse',returnMode='adaptive'"),
            ("const stock={arrows:20,kit:10}", "const stock={arrows:20,reserve:20,kit:10}"),
            ("if(i<=1)kit.pouch", "if(i===1)kit.pouch"),
            (
                "if(i===0)entities.push({id:'spellbook',kind:'item',holder:id});",
                """if(i===0){
      for(const [what,key] of [['Dagger','ref-dagger'],['Shortbow','ref-bow'],['Spear','ref-spear'],
          ['Arrows (20)','ref-ammo'],['Quiver','ref-quiver'],["Explorer's Pack",'ref-pack'],["Traveler's Clothes",'ref-clothes']])lend(id,what,key);
    }""",
            ),
            ("readableBook:()=>i===0&&held('spellbook')===id", "readableBook:()=>false"),
            (
                "spellbook:{holder:held('spellbook'),sourceRef:selected(picks[level][0]).bookRef}",
                "spellbook:null",
            ),
            (
                "const roomFor=i=>15*free(i)-worn(i)-10;",
                "const roomFor=i=>15*free(i)-worn(i)-10-(i==='wizard'?0.66:0);",
            ),
            (
                "    function rearm(){",
                """    function rearm(){
      for(let k=0;k<2;k++){
        if(!step('wizard','retrieve-weapon'))break;
        pause(6);
      }""",
            ),
        ],
    )
    install(
        files,
        source.ARENA,
        [
            (
                "let rogueWeapon='Shortbow';",
                """let rogueWeapon='Shortbow',subWeapon='ref-bow';
  function referenceWeapon(i,feet){
    const id=ids[i],melee=feet<=5,weapon=melee?'ref-dagger':'ref-bow';
    const label=melee?'Dagger':'Shortbow';
    if(!melee&&(feet>80||stock.reserve<=0||held('ref-ammo')!==id))return null;
    if(held(weapon)!==id){
      const lost=dropped.get(weapon),zone=current==='road'?'junction':current;
      if(!lost||lost.zone!==zone||lost.owner!==id||held(weapon)!==null||
         !(pc[i].length===3?near(pc[i],lost.point):measure(deal.grid,pc[i],lost.point)<=5))return null;
      events({action:'retrieve-dropped-weapon',id,weapon,objectInteraction:1},
        [{kind:'custody',entityId:weapon,fromHolder:null,toHolder:id,at:zone}]);
      dropped.delete(weapon);
    }
    subWeapon=weapon;
    return {label,melee,weapon};
  }""",
            ),
            (
                "    if(i===3&&before.hp>0&&!able(a)",
                """    if(i===0&&before.hp>0&&!able(a)&&held(subWeapon)===ids[i]){
      const zone=current==='road'?'junction':current;
      dropped.set(subWeapon,{owner:ids[i],zone,point:[...pc[i]]});
      events({action:'drop-held-weapon',id:ids[i],weapon:subWeapon,point:[...pc[i]],sourceRef:ref('unconscious')},
        [{kind:'custody',entityId:subWeapon,fromHolder:ids[i],toHolder:null,at:zone}]);
    }
    if(i===3&&before.hp>0&&!able(a)""",
            ),
            (
                source.section(
                    files,
                    source.ARENA,
                    "    if(i===0&&range<=120){const rank=cast",
                    "    const name=['Ray of Frost'",
                ),
                """    if(i===0){
      const chosen=referenceWeapon(i,range);
      if(!chosen)return true;
      const {label,melee,weapon}=chosen;
      own(i,ids[i],'Ref '+label,ref(label),()=>{
        if(!melee)stock.reserve--;
        t=targetAfterRedirect(t,i);
        const roll=attackRoll(d,p.stat[1]+p.pb,t.e.m.ac,melee?0:edge,20,a,t.e);
        return {weapon,range:dist(pc[i],t.xy),target:t.id,hit:!!roll,reserve:stock.reserve,
          damage:roll?damage(t,d.sum(roll,melee?4:6)+p.stat[1]):null};
      });
      return true;
    }
""",
            ),
            ("if(!t.i&&deal.resources&&roll.hit", "if(!t.i&&struck.p.cls!=='Ref'&&deal.resources&&roll.hit"),
            (
                "if(roll.hit&&i===0)target.speedUntil=i;",
                "if(roll.hit&&label==='Ray of Frost')target.speedUntil=i;",
            ),
            ("danger&&label!=='Rapier',label", "danger&&!['Rapier','Ref Dagger'].includes(label),label"),
            (
                source.section(
                    files,
                    source.ARENA,
                    "      if(!i){\n        const rank=cast(i,'Magic Missile',1);",
                    "      const name=['Ray of Frost'",
                ),
                """      if(i===0){
        const chosen=referenceWeapon(i,feet);
        if(!chosen)return true;
        const {label,melee,weapon}=chosen;
        own(i,id,'Ref '+label,ref(label),()=>{
          if(!melee)stock.reserve--;
          return {...strike('Ref '+label,p.stat[1]+p.pb,melee?4:6,p.stat[1]),weapon,reserve:stock.reserve};
        });
        return true;
      }
""",
            ),
        ],
    )
    return seal(work, files)


def run(d, n, keys):
    require(
        not d.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(keys) <= set(TRIALS),
        "external only",
    )
    parent = d / "programs" / load(d, "package")
    if not (d / "refs.gz").exists():
        src = {l: edition(d / "refs", parent, l) for l in PINS}
        old = {}
        for l, p in src.items():
            qs = [q for q in sim.field_window.cases("1A") if q["level"] == l]
            values = sim.jobs([*sim.NODE, str(HERE / "den_checkpoint.mjs"), str(p / "adventure")], qs, n, 2)
            require([x["q"] for x in values] == qs, "wrong reference anchor")
            old.update({(l, x["q"]["seed"]): x for x in values})
        anchors = [old[q["level"], q["seed"]] for q in sim.field_window.cases("1A")]
        record(d, "refs", {str(k): p.name for k, p in src.items()})
        record(d, "old-ref", anchors)
        print("Ref", len(anchors), digest(anchors), flush=True)
    owners = {int(k): d / "refs" / p for k, p in load(d, "refs").items()}
    for key in keys or TRIALS:
        qs = shaft_runs.cases(key)
        group = {}
        for l, p in owners.items():
            verify_bundle(p, p.name)
            for x in sim.work(p, [q for q in qs if q["level"] == l], n):
                q = x["q"]
                group[l, q["seed"], q["grid"]] = x
        ready = [group[q["level"], q["seed"], q["grid"]] for q in qs]
        record(d, "ref-" + key, ready)
        print(key, len(ready), sum(x["reason"] == "delivered" for x in ready), digest(ready), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
