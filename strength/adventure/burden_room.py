"""Meter equipment, hands and real pre-entry spell payments in the existing 4D clock."""

import argparse
import json
from pathlib import Path

from . import burden_sheets as stock
from . import life_after as after
from . import life_room as room
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
AID = "aftermath_shop.mjs"
ROOM = "workshop.mjs"
MODES = ("travel", "cache", "scale")
COST = ("normal", "strict")


def inventory(kit):
    result = []
    for id0, data in kit.items():
        for entry in data["inventory"]:
            label = entry["name"]
            rule = stock.item(label)
            row = {
                "id": entry["id"],
                "holder": id0,
                "kind": "plain",
                "held": entry["held"],
                "uid": label + "|XPHB",
                "sourceRef": rule["ref"],
            }
            if label == "Shield":
                row.update(shield=True, equipped=True)
            if label == stock.POUCH:
                row["kind"] = "component-pouch"
            if label == "Spellbook":
                row.update(kind="spellbook", owner=id0)
            result.append(row)
        if data["coins"]:
            result.append(
                {
                    "id": id0 + "-coins",
                    "kind": "gold",
                    "holder": id0,
                    "held": False,
                    "quantity": data["coins"],
                    "valueCp": 100,
                    "sourceRef": "5etools-src/data/book/book-xphb.json#/bookData/0/data/6",
                }
            )
    return result


def apply(address, who, mode, policy, *, legacy=False):
    require(policy in COST and mode in MODES, "unknown burden setting")
    parent = after.expanded(address, grip=True, rush=True)
    files = room.base.files(parent)
    b = json.loads(files["workshop.json"])
    kit = stock.party(who, mode)
    require(
        [k.split(":")[0] for k in b["picks"]] == [x["cls"] for x in kit.values()]
        and all(b["strength"][k] == v["strength"] for k, v in kit.items()),
        "loadout mismatch",
    )
    mage = stock.read("spells/spells-xphb.json")["spell"][216]
    b["rules"]["Mage Armor"] = {
        "ref": "5etools-src/data/spells/spells-xphb.json#/spell/216",
        "row": mage,
        "sha256": digest(mage),
    }
    b.update(stock=kit, strict=policy == "strict", items=inventory(kit))
    files["workshop.json"] = encode(b)
    files["burden_move.mjs"] = (HERE / "burden_move.mjs").read_bytes()
    install(
        files,
        ROOM,
        [
            (
                "import {AdventureSession}",
                "import {travel} from './burden_move.mjs';\nimport {AdventureSession}",
            ),
            (
                "{createCastingInventory},{createInformationResolver",
                "{createCastingInventory,bindCustodyEventInventory},{createInformationResolver",
            ),
            (
                "const inventory=createCastingInventory",
                """need(items.length===0,'unknown equipment');
  items=binding.items.map(x=>({...x}));
  const armorUntil=new Map(), dropped=[];
  const inventory=createCastingInventory""",
            ),
            (
                "id,hands:2,canSpeak:true,sourceRef:REF",
                "id,hands:2,canSpeak:true,wearingArmor:!!binding.stock[id].armor,sourceRef:REF",
            ),
            (
                "const exit=extend?.({roster,",
                """function defense(id){
    const kit=binding.stock[id],now=travel(binding.stock,inventory,id);
    const value=kit.baseAC-2*Number(kit.shield)+2*Number(now.shield);
    return value+(kit.cls==='Wizard' && (armorUntil.get(id)??0)>clock()?3:0);
  }
  const baggage=()=>roster.map(id=>({id,...travel(binding.stock,inventory,id),actual:defense(id),
    expected:member(id).actor.p.ac,armorUntil:armorUntil.get(id)??null}));
  function release(id){
    const a=member(id).actor;
    if(a.hp!==0||!inventory.forActor(id).read().held.length)return;
    const event=bindCustodyEventInventory({inventory:inventory.forActor(id),actor:a,session,assess:({held})=>{
      const ids=held.filter(x=>!x.shield).map(x=>x.id);
      return ids.length?{status:'drop',ids,retainedIds:held.filter(x=>x.shield).map(x=>x.id),
        cause:'unconscious',sourceRefs:['5etools-src/data/conditionsdiseases.json#/condition/29']}:{status:'unchanged'};
    }}).apply();
    if(event.ids.length)dropped.push([id,clock(),event.ids]);
  }
  const exit=extend?.({stock:binding.stock,strict:binding.strict,defense,release,roster,""",
            ),
            (
                "  const prior=cast(",
                """  const armor=cast('prior-armor','Mage Armor',o=>phase==='prior'&&!binding.stock[o.actorId].armor&&
    binding.stock[o.actorId].cls==='Wizard'&&!armorUntil.has(o.actorId)?[o.actorId]:[],
    ctx=>({ok:true,apply:true}),ctx=>armorUntil.set(ctx.actorId,clock()+28800));
  const prior=cast(""",
            ),
            ("adapters:[dispel,prior,", "adapters:[dispel,armor,prior,"),
            (
                "return {party,inventory,player:",
                "return {party,inventory,baggage,drops:()=>structuredClone(dropped),player:",
            ),
        ],
    )
    install(
        files,
        "life_guard.mjs",
        [
            ("[c.clock(),window,tag]", "[c.clock()-c.entryAt,window,tag]"),
            (
                "const slot='swing/'+c.clock()",
                "const slot='swing/'+(c.clock()-c.entryAt)",
            ),
            (
                "if(!b.hp)dodging.delete(id);",
                "if(!b.hp){dodging.delete(id);c.release(id);}",
            ),
            (
                "return {adapters,save,death,hit,evasive,swing,extra,",
                "return {adapters,save,death,hit,evasive,swing,extra,defense:c.defense,",
            ),
        ],
    )
    install(
        files,
        "workshop_exit_policy.mjs",
        [
            (
                "ac=a.p.ac+(inventory.forActor(id).read().usingShield?2:0)",
                "ac=support.defense(id)",
            )
        ],
    )
    text = files[AID].decode()
    start = text.index("  function load(id, target)")
    end = text.index("  function begin(id)", start)
    text = text[:start] + (HERE / "burden_aid.js.inc").read_text() + "\n" + text[end:]
    files[AID] = ("import {shopLoad} from './burden_move.mjs';\n" + text).encode()
    install(
        files,
        AID,
        [
            (
                "const spent = Math.min(feet - old, available);",
                "const spent = Math.min(feet-old,5*Math.floor(available/5));",
            )
        ],
    )
    if not legacy:
        install(
            files,
            AID,
            [
                (
                    "  const attempted = new Map(),",
                    "  const observed=new Map();\n  const attempted = new Map(),",
                ),
                (
                    "at(id)===stop ? !actor(t).stable : !tried(id,t)",
                    """at(id)===stop ? !actor(t).stable :
                !tried(id,t) && !(actor(t).stable && observed.get(t)?.has(id))""",
                ),
                (
                    "      logAt('aid-check', { id, room: at(id), target, die, mod, success, action });",
                    """      const witnesses=success?roster.filter(x=>x===id||inReach(x,target)):[];
      if(success)observed.set(target,new Set(witnesses));
      logAt('aid-check', {id,room:at(id),target,die,mod,success,action,witnesses});""",
                ),
                (
                    "for (const t of roster) if (inReach(id, t) && able(t)) attempted.get(id)?.delete(t);",
                    """for(const t of roster){
      if (!actor(t).stable)observed.delete(t);
      if (inReach(id,t)&&able(t))attempted.get(id)?.delete(t);
    }""",
                ),
            ],
        )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "if(disengaged)return null;",
                """if(disengaged)return null;
    // Only leaving reach can trigger. This straight lane turns after 20 feet.
    const next=along(id)+Math.min(20-along(id),left);
    if(at(id)==='13'&&next<20&&shellDistance()+Math.max(0,next-front)<=10)return null;""",
            ),
            (
                "at(id)==='13' && aid.subject(id) && !openMain(id) && left===0 && movement(id)===15",
                "at(id)==='13' && aid.subject(id) && !openMain(id) && left<5 && movement(id)>0",
            ),
        ],
    )
    return room.base.seal(parent.parent, files)


def driver():
    body = room.driver()
    script = body["driver.mjs"].decode()
    start = script.index("  const dagger =")
    end = script.index("  const h = openWorkshopExit", start)
    script = script[:start] + script[end:]
    start = script.index("  const begin=start(h);")
    end = script.index("  const orders =", start)
    script = (
        script[:start]
        + (HERE / "burden_start.js.inc").read_text()
        + "\n"
        + script[end:]
    )
    start = script.index("for(const q of JSON.parse(jobs))")
    script = script[:start] + (HERE / "burden_end.js.inc").read_text()
    body["driver.mjs"] = script.encode()
    install(
        body,
        "driver.mjs",
        [
            ("    items: [dagger],", "    items: [],"),
            (
                """      case 'carry':
        spend(find('withdraw-dash'));
        move();""",
                """      case 'carry':
        move();
        if(h.player.view(id).observation.visible.room!=='retreat-safe' &&
          (spend(find('withdraw-dash')) || spend(find('surge-dash'))))move();""",
            ),
            (
                "    begin,\n    end: state(h),",
                "    before,begin,preparation,epoch,initialEquipment,endingEquipment:h.baggage(),dropped:h.drops(),\n    end: state(h),",
            ),
        ],
    )
    return body


def requests(who, n, confirm=False):
    return [
        {
            "day": "4D",
            "mode": "straight",
            "layout": "near",
            "focus": "first",
            "who": who,
            "seed": start + i,
            "control": who == "Ref",
            "blocked": False,
            "plan": "mass",
        }
        for start in ((35812901, 36244101) if confirm else (34151701, 34974401))
        for i in range(n)
    ]


def run(root, n, workers, *, confirm=False, legacy=False):
    require(
        not root.exists() and not root.is_relative_to(ROOT) and 1 <= n <= 256,
        "fresh outside workspace",
    )
    bases, _ = room.prepare(root)
    runner = room.base.seal(root, driver()) / "driver.mjs"
    index = []
    require(not (confirm and legacy), "no retrospective control in fresh sample")
    for mode in ("travel",) if confirm else MODES:
        for policy in COST:
            for who in room.NAMES:
                version = apply(bases["mass", who], who, mode, policy, legacy=legacy)
                jobs = requests(who, n, confirm)
                rows = room.stone_days.jobs(
                    [*room.stone_days.NODE, str(runner), str(version)], jobs, workers, 2
                )
                verify_bundle(version, version.name)
                require([r["q"] for r in rows] == jobs, "wrong schedule")
                index.append(
                    [mode, policy, who, version.name, digest(jobs), digest(rows)]
                )
                write(
                    root / (mode + "-" + policy + "-" + who + ".jsonl"),
                    room.stone_days.lines(rows),
                )
                print(mode, policy, who, len(rows), flush=True)
    write(
        root / "ledger.json",
        encode(
            {
                "rankEligible": False,
                "windows": n,
                "driver": runner.parent.name,
                "batches": index,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--n", type=int, default=64)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--legacy", action="store_true")
    p.add_argument("--confirm", action="store_true")
    args = p.parse_args()
    run(
        args.root.resolve(),
        args.n,
        args.workers,
        confirm=args.confirm,
        legacy=args.legacy,
    )
