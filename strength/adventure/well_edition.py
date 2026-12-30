"""Bind only the H3-H8 shaft of the signed, paid 1A trial."""

import json
from pathlib import Path

from strength.storage import ROOT

from . import lane_results as upstream
from . import shaft_edition
from .chain_catalog import read, require
from .continuity_edition import install, opened, seal
from .validation import digest, encode

HERE = Path(__file__).parent
ARENA = shaft_edition.ARENA
DAY = shaft_edition.SCENE
BIND = "adventure/ambush-binding.json"
REFS = {
    "well-fall": ("trapshazards.json", "/hazard/22", "Falling", "XPHB"),
    "well-collision": ("trapshazards.json", "/hazard/24", "Falling onto a Creature", "TCE"),
    "well-dodge": ("actions.json", "/action/11", "Dodge", "XPHB"),
    "well-climb": ("variantrules.json", "/variantrule/29", "Climbing", "XPHB"),
    "well-grip": ("conditionsdiseases.json", "/condition/29", "Unconscious", "XPHB"),
    "well-attack": ("actions.json", "/action/2", "Attack", "XPHB"),
    "well-prone": ("conditionsdiseases.json", "/condition/23", "Prone", "XPHB"),
    "well-feather": ("spells/spells-xphb.json", "/spell/133", "Feather Fall", "XPHB"),
}


def sources():
    all_refs = {}
    for k, (name, ptr, label, source) in REFS.items():
        obj = read(name, ptr)
        require((obj["name"], obj["source"]) == (label, source), "wrong rule")
        all_refs[k] = {"ref": f"5etools-src/data/{name}#{ptr}", "sha256": digest(obj)}
    return all_refs


def parents(root):
    info = upstream.public()
    return {k: root / "stage" / v for k, v in info["programs"].items()}


def build(work, parent):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external program")
    files = opened(parent)
    work.mkdir(exist_ok=True)
    data = json.loads(files[BIND])
    refs = sources()
    require(refs == json.loads((HERE / "well_sources.json").read_text()), "different hazard rules")
    data["refs"].update(refs)
    files[BIND] = encode(data)
    files["adventure/well_rules.mjs"] = (HERE / "well_rules.mjs").read_bytes()
    support = (HERE / "well_chamber.js.inc").read_text()
    caster = b"function protect(a,id,spell)" in files[ARENA]
    if caster:
        support = "    const wardFall=()=>protect(day.party[0],ids[0],'Feather Fall');\n" + support.replace(
            "armRef();", "need(false,'no replacement');"
        )
        install(
            files,
            ARENA,
            [
                ("offTurn:spell==='Shield'&&!a.special.onTurn", "offTurn:!a.special.onTurn"),
                ("spell==='Shield'&&!a.special.onTurn?previous:true", "!a.special.onTurn?previous:true"),
            ],
        )
        install(
            files,
            "adventure/native_payments.mjs",
            [
                (
                    "const offTurn=reacting&&spell==='Shield'&&!a.special.onTurn;",
                    "const offTurn=reacting&&!a.special.onTurn;",
                ),
                (
                    "if(c.spell==='Shield'&&!a.special.onTurn)a.slotTurn=priorSlot;",
                    "if(!a.special.onTurn)a.slotTurn=priorSlot;",
                ),
            ],
        )
    else:
        support = "    const wardFall=()=>false,armRef=()=>{subWeapon='ref-dagger';};\n" + support
    files[ARENA] = (
        b"import {span,below,avoid,split,lastRung,grips,canSeeFall,landing,upperThreat,freeHand,approach} from './well_rules.mjs';\n"
        + files[ARENA]
    )
    install(
        files,
        ARENA,
        [
            (
                "      if(!roomState.bound)advance(r,summit,r.e.m.speed-(r.speedUntil===null?0:10));",
                """      if(well.mode!=='closed'&&ahead()&&rung(ahead()).exposed&&rung(ahead()).depth===5){
        if(!roomState.bound)advance(r,summit,r.e.m.speed-(r.speedUntil===null?0:10),0);
        witness('flight-obstructed',{id:r.id,point:r.xy});
        return true;
      }
      if(!roomState.bound)advance(r,summit,r.e.m.speed-(r.speedUntil===null?0:10));""",
            ),
            ("    function heard(r){", support + "    function heard(r){"),
            (
                "      if(heard(r))return true;",
                """      const climber=lipGuard(r);
      if(!climber&&heard(r))return true;""",
            ),
            (
                "const options=standing(), t=peer(r.id,rd,which+'-attack',options,v=>v.id,v=>range(r.xy,v.xy));",
                """const options=standing();
      if(climber)options.push(climber);
      const t=peer(r.id,rd,which+'-attack',options,v=>v.id,v=>v.below?5:range(r.xy,v.xy));""",
            ),
            (
                "const feet=range(r.xy,t.xy),melee=feet<=5,wolf=",
                "const feet=t.below?5:range(r.xy,t.xy),melee=feet<=5,wolf=",
            ),
            (
                "||wolf&&activeEnemies().some(u=>u!==r&&closeEnough(u.xy,t.xy)",
                "||wolf&&!t.below&&activeEnemies().some(u=>u!==r&&closeEnough(u.xy,t.xy)",
            ),
            (
                "const penalty=!melee&&(feet>30||prone.has(t.id))",
                "const penalty=!!(t.below&&rung(t.id).dodge)||!melee&&(feet>30||prone.has(t.id))",
            ),
            (
                "const roll=shot(r.id,t.id,feet,4,struck.p.ac+(!t.i&&shieldOn?5:0),adv,penalty,'foe');",
                """const roll=shot(r.id,t.id,feet,4,struck.p.ac+(!t.i&&shieldOn?5:0)+(t.below?well.cover:0),adv,penalty,t.below?'guard-at-lip':'foe');""",
            ),
            (
                "        return {...roll,...result,extra,save,prone:prone.has(t.id)};",
                """        if(t.below)checkGrip(t,r,save);
        return {...roll,...result,extra,save,prone:prone.has(t.id),...(t.below&&{below:true,adv,penalty,cover:well.cover,rd})};""",
            ),
            (
                "        const stage=line.indexOf(id),prior=line[stage-1],b=shaftState.below[id];",
                """        if(atFoot.has(id)){waitBelow(id);return true;}
        const stage=line.indexOf(id),prior=line.slice(0,stage).reverse().find(v=>!atFoot.has(v)),b=shaftState.below[id];
        b.dodge=false;
        if(b.returning){
          if(frame.now>=b.due){
            b.due=null;b.depth=30;b.ready=false;b.lands=frame.now;b.landing=false;
            atFoot.add(id);roomState.base=[...atFoot];waitBelow(id);
          }
          return true;
        }
        if(response(id))return true;
        if(b.waiting&&!(standing().length&&lit(summit)&&!guardAtLip())){
          witness('hold-below',{id,depth:b.depth});return true;
        }
        if(b.waiting)witness('clear-signal',{id,from:standing()[0].id});
        b.waiting=false;""",
            ),
            (
                "          spent=Math.min(Math.max(0,debt-10),10*Math.floor((p.speed-rise)/10));",
                "          spent=approach(b.depth,p.speed,rise).spent;",
            ),
            (
                "             atMouth:activeEnemies().filter(t=>!distCell(t.xy,summit)).map(t=>t.id)});",
                """             atMouth:activeEnemies().filter(t=>!distCell(t.xy,summit)).map(t=>t.id)});
          if(!step)reachGuard(i,rise,spent);""",
            ),
            ("      const next=line.find(t=>!arrived.has(t));", "      const next=ahead();"),
            (
                "      if(arrived.size===line.length||!activeEnemies().length||standing().length)return false;",
                """      if(!ahead()||!activeEnemies().length||standing().length)return false;
      const contender=ahead();
      if(well.mode!=='closed'&&!rung(contender).waiting&&guardAtLip()&&able(sheet(contender))&&!rung(contender).gaveUp&&
         (rung(contender).due===null||rung(contender).due<=now+180)&&lightUntil()>frame.now)return false;""",
            ),
            (
                "      witness('deployment-open',{remaining:line.filter(id=>!arrived.has(id))});",
                "      witness('deployment-open',{remaining:line.filter(id=>!onFloor(id))});",
            ),
            (
                "          if(arrived.size<line.length){\n            const next=line.find(id=>!arrived.has(id));",
                """          if(!activeEnemies().length&&line.some(v=>rung(v).returning&&!onFloor(v))){
            roomState.separated=true;return true;
          }
          if(atFoot.size&&!standing().length&&!ahead()){
            roomState.separated=true;return true;
          }
          if(ahead()){
            const next=ahead();""",
            ),
            (
                "roomState.rally=line.filter(id=>!arrived.has(id)).map",
                "roomState.rally=line.filter(id=>!onFloor(id)).map",
            ),
        ],
    )
    # A weapon carried on the body is not in a hand. Never drop a
    # sheathed bow when the climber has no weapon equipped.
    drop = [
        (
            "if(i===3&&before.hp>0&&!able(a)&&held(rogueWeapon)",
            "if(i===3&&(!roomState.gripping?.includes(ids[i])||roomState.drawn?.includes(ids[i]))&&before.hp>0&&!able(a)&&held(rogueWeapon)",
        )
    ]
    if not caster:
        drop.append(
            (
                "if(i===0&&before.hp>0&&!able(a)&&held(subWeapon)",
                "if(i===0&&(!roomState.gripping?.includes(ids[i])||roomState.drawn?.includes(ids[i]))&&before.hp>0&&!able(a)&&held(subWeapon)",
            )
        )
    install(
        files,
        ARENA,
        [
            *drop,
            (
                "        const result=harm(t.i,amount,roll.critical);",
                """        if(t.below){roomState.gripping=[t.id];roomState.drawn=[...armed];}
        const result=harm(t.i,amount,roll.critical);
        if(t.below){delete roomState.gripping;delete roomState.drawn;}""",
            ),
        ],
    )
    # A weapon in the shaft has no fictitious upstairs pickup square.
    for weapon in ["rogueWeapon"] if caster else ["rogueWeapon", "subWeapon"]:
        install(
            files,
            ARENA,
            [
                (
                    "dropped.set("
                    + weapon
                    + ",{owner:ids[i],zone"
                    + (",point:" if weapon == "subWeapon" else ":current==="),
                    "dropped.set("
                    + weapon
                    + ",{owner:ids[i],zone:roomState.gripping?.includes(ids[i])?'shaft-foot':"
                    + ("zone,point:" if weapon == "subWeapon" else "current==="),
                ),
                (
                    "weapon:" + weapon + ",point:[...pc[i]],sourceRef:ref('unconscious')",
                    "weapon:"
                    + weapon
                    + ",point:roomState.gripping?.includes(ids[i])?'shaft-foot':[...pc[i]],sourceRef:ref('unconscious')",
                ),
            ],
        )
    install(
        files,
        DAY,
        [
            (
                "    function step(id,key,condition=()=>true){",
                """    const belowParty=new Set();
    function step(id,key,condition=()=>true){
      if(belowParty.has(id))return false;""",
            ),
            (
                "        const living=mobile();",
                "        const living=mobile().filter(id=>!belowParty.has(id));",
            ),
            (
                "      return foot()&&mobile().length>0;",
                "      return mobile().filter(id=>!belowParty.has(id)).every(id=>able(actor(id)))&&mobile().some(id=>!belowParty.has(id));",
            ),
            (
                "    if(npc.interior().rally&&!rejoin(npc.interior().rally))",
                """    for(const id of npc.interior().base??[])belowParty.add(id);
    if(belowParty.size)record('separate-base',{below:[...belowParty]});
    if(npc.interior().rally&&!rejoin(npc.interior().rally))""",
            ),
            (
                "      const order=npc.marchOrder();\n      if(direction==='up'",
                "      const order=npc.marchOrder().filter(id=>!belowParty.has(id));\n      if(direction==='up'",
            ),
            (
                "          if(rolled.damage){\n            if(!rescue(direction==='down')||actor(id).dead)return false;",
                """          if(rolled.damage){
            if(belowParty.size&&direction==='down'&&!able(actor(id)))return false;
            if(!rescue(direction==='down')||actor(id).dead)return false;""",
            ),
            (
                "      if(!shaft('down')||!march('h8','h6'))return end('descent-open');",
                """      if(!shaft('down'))return end('descent-open');
      if(belowParty.size){
        record('joined-base',{below:[...belowParty]});
        belowParty.clear();
        if(!rescue(true))return end('base-care-open');
      }
      if(!march('h8','h6'))return end('descent-open');""",
            ),
        ],
    )
    return seal(work, files)
