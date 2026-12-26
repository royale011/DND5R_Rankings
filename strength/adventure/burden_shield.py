"""Live Shield and an optional ally's counter, confined to the golem's sword turns."""

import argparse
import json
from pathlib import Path

from . import burden_room as room
from . import controlled_rules
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
STYLES = ("hit", "announced", "support")


def version(address, policy):
    require(policy in (*STYLES, "reserve"), "unknown disclosure")
    files = room.room.base.files(address)
    cfg = json.loads(files["workshop.json"])
    prior = address.parent / cfg["native"]
    native = room.room.base.files(prior)
    unit = "runtime/standard/tier-adventure-days/trial/"
    name = "adventure/native_payments.mjs"
    # Reuse only the verified triggered cost binding. Actor.hit, actual
    # clocks, concentration and damage rules stay in the parent assembly.
    _, native[name] = controlled_rules.transform(
        native[unit + "actors.mjs"], native[name], native[unit + "healing.mjs"]
    )
    native["adventure/controlled-trigger.mjs"] = controlled_rules.HOOK
    next0 = room.room.base.seal(address.parent, native)
    cfg["native"] = next0.name
    s = room.stock.read("spells/spells-xphb.json")["spell"][304]
    require(
        s["source"] == "XPHB"
        and s["name"] == "Shield"
        and s["time"][0]["unit"] == "reaction"
        and s["components"] == {"v": True, "s": True}
        and "+5" in str(s["entries"]),
        "different Shield",
    )
    monster = cfg["rules"]["Iron Golem"]["row"]
    require(
        monster["con"] == 20
        and "con" not in monster.get("save", {})
        and any(x.get("name") == "Magic Resistance" for x in monster["trait"]),
        "unexpected golem",
    )
    cfg["rules"]["Shield"] = {
        "ref": "5etools-src/data/spells/spells-xphb.json#/spell/304",
        "row": s,
        "sha256": digest(s),
    }
    files["workshop.json"] = encode(cfg)
    binder = files["own-turn-binding.mjs"]
    require(binder.count(prior.name.encode()) >= 2, "changed turn authority")
    files["own-turn-binding.mjs"] = binder.replace(
        prior.name.encode(), next0.name.encode()
    )
    files["burden_reaction.mjs"] = (HERE / "burden_reaction.mjs").read_bytes()
    if policy == "reserve":
        # Enemy ignores spells cast in response to its own sword strike.
        # This only uses the sequence it can perceive, not a spell name.
        install(
            files,
            "burden_reaction.mjs",
            [("const rank0=witnessed?available()[0]:null;", "const rank0=null;")],
        )
    install(
        files,
        "life_guard.mjs",
        [("return {adapters,save,death,", "return {aura,adapters,save,death,")],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "import {protection}",
                "import {atTrigger} from '../"
                + next0.name
                + "/adventure/controlled-trigger.mjs';\nimport {shopLoad,travel} from './burden_move.mjs';\nimport {barrier} from './burden_reaction.mjs';\nimport {protection}",
            ),
            (
                "const stats=enemyEffects({support,dice,",
                """const shield=barrier({c,support,policy:POLICY,log:logAt,enemy:MAGE,owner,clock,world,visible,distance,atTrigger,
      freeHand:id=>{
        const t=aid.subject(id);
        return travel(c.stock,inventory,id).hands>(!t?0:shopLoad(c,id,t).grip?1:2);
      },
      available:()=>ranks('Counterspell','reaction'),interruptEnemy:()=>npc.useMageReaction(),
      castEnemy:rank=>{
        const req={actorId:MAGE,adapterId:'hostile-counterspell',claim:{spell:'Counterspell',channel:'reaction',rank}};
        const snap=mageSnapshot();
        const [ticket]=io.enumerate(req,snap);
        need(ticket&&io.commit(req,{...ticket,expectedVersion:snap.version,actionId:'ward-counter-'+round}), 'unpaid counter');
      }});
  const stats=enemyEffects({shield,support,dice,""".replace(
                    "POLICY", json.dumps(policy)
                ),
            ),
            (
                "support.begin(owner());",
                "support.begin(owner());shield.begin(owner());",
            ),
            (
                "stats.sword(choice.target,shellFeet)",
                "stats.sword(choice.target,shellFeet,true)",
            ),
        ],
    )
    install(
        files,
        "workshop_exit_policy.mjs",
        [
            ("enemyEffects({support,", "enemyEffects({shield,support,"),
            ("disadvantage=false,feet})", "disadvantage=false,feet,trigger=false})"),
            (
                "const a=member(id).actor,ac=support.defense(id);",
                "const a=member(id).actor;let ac=shield.ac(id);",
            ),
            (
                "const hit=face===20||face!==1&&face+bonus>=ac;",
                """const lands=()=>face===20||face!==1&&face+bonus>=ac;
    if(trigger && lands() && shield.hit(id,face,bonus,ac)) ac=shield.ac(id);
    const hit=lands();""",
            ),
            (
                "const sword=(id,feet)=>attack({id,bonus:13,",
                "const sword=(id,feet,trigger=false)=>attack({id,trigger,bonus:13,",
            ),
        ],
    )
    return room.room.base.seal(address.parent, files)


def driver():
    files = room.driver()
    install(
        files,
        "driver.mjs",
        [
            ("['follow','surge-dash'", "['shield-response','follow','surge-dash'"),
        ],
    )
    return files


def run(base, root, workers, pilot=False, reserve=False):
    require(
        not root.exists()
        and not root.is_relative_to(ROOT)
        and not base.is_relative_to(ROOT),
        "external workspace",
    )
    root.mkdir(parents=True)
    entry = room.room.base.seal(root, driver()) / "driver.mjs"
    batches = []
    schedule = json.loads((base / "ledger.json").read_bytes())
    for style in ("reserve",) if reserve else STYLES:
        for kit, policy, who, version0, request, _ in schedule["batches"]:
            if (kit, policy) != ("travel", "normal"):
                continue
            address = version(base / "bases/workshop_exit" / version0, style)
            inputs = room.requests(who, schedule["windows"], True)
            require(digest(inputs) == request, "wrong targets")
            if pilot:
                inputs = inputs[:8]
            rows = room.room.stone_days.jobs(
                [*room.room.stone_days.NODE, str(entry), str(address)],
                inputs,
                workers,
                2,
            )
            verify_bundle(address, address.name)
            require([r["q"] for r in rows] == inputs, "wrong observations")
            casts = sum(
                e["type"] == "shield-response" for b in rows for e in b["effects"]
            )
            require(casts, "no legal reactions")
            print(style, who, len(rows), casts, flush=True)
            batches.append([style, who, address.name, digest(rows)])
            write(
                root / (style + "-" + who + ".jsonl"), room.room.stone_days.lines(rows)
            )
    write(
        root / "ledger.json",
        encode(
            {
                "rankEligible": False,
                "pilot": pilot,
                "driver": entry.parent.name,
                "batches": batches,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--reserve", action="store_true")
    a = p.parse_args()
    run(a.base.resolve(), a.root.resolve(), a.workers, a.pilot, a.reserve)


def factor(base, root, workers):
    """Close the two-by-two comparison on Ref only, without choosing any daily policy."""
    require(
        not root.exists()
        and not root.is_relative_to(ROOT)
        and not base.is_relative_to(ROOT),
        "external check",
    )
    root.mkdir()
    schedule = json.loads((base / "ledger.json").read_bytes())
    parent = next(
        s[3] for s in schedule["batches"] if s[:3] == ["travel", "normal", "Ref"]
    )
    pre = version(base / "bases/workshop_exit" / parent, "announced")
    programs = room.room.base.files(pre)
    install(
        programs,
        "burden_reaction.mjs",
        [("const rank0=witnessed?available()[0]:null;", "const rank0=null;")],
    )
    address = room.room.base.seal(pre.parent, programs)
    entry = room.room.base.seal(root, driver()) / "driver.mjs"
    inputs = room.requests("Ref", 256, True)
    rows = room.room.stone_days.jobs(
        [*room.room.stone_days.NODE, str(entry), str(address)], inputs, workers, 2
    )
    verify_bundle(address, address.name)
    require([r["q"] for r in rows] == inputs, "unmatched observation")
    write(root / "factor.json", encode([address.name, digest(rows), rows]))
