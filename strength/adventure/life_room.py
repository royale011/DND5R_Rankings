"""Rebuild the original two-room expedition and change only the second seat.
All seals, policy choices and comparison conditions are fixed before play.
"""

import argparse
import json
from pathlib import Path

from . import aftermath_edition as base
from . import party_edition, retry_leave, retry_local, stone_days
from . import workshop_edition as workshop
from .cove_eye_edition import install
from .field_profiles import require
from .life_trial import CLASSES
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
SLOT = "cleric"
STRENGTH = {
    "Cleric": 8,
    "Wizard": 8,
    "Paladin": 20,
    "Fighter": 10,
    "Barbarian": 20,
    "Ref": 12,
}
PINS = {
    "Paladin": (
        "3a282030fe790e9f8ce07768caadce5e8f211c6840b74f3616fdccfb5aa0b53f",
        [24, 33, 35],
    ),
    "Fighter": (
        "00ade2185686e9bb289b06071bd9cd2bff33c9565bfa6f71f176b2f2c51a2fa3",
        [24, 38, 45, 46],
    ),
    "Barbarian": (
        "62e28af3b409568a6cbf067e228052f38d4815c3bf20584eaaf407c2df0ba6c0",
        [25, 28, 35, 42, 46],
    ),
}
NAMES = (*CLASSES, "Ref")
COHORT = (28246201, 28974101)


def source(name, config):
    if name in PINS:
        pin, indices = PINS[name]
        file = f"5etools-src/data/class/class-{name.lower()}.json"
        raw = (ROOT / file).read_bytes()
        require(sha(raw) == pin, "changed class")
        cls = json.loads(raw)

        def put(key, ptr, row):
            config["rules"][key] = {
                "ref": file + "#" + ptr,
                "row": row,
                "documentSha256": pin,
                "sha256": digest(row),
            }

        put(
            name + "-weapons",
            "/class/1/startingProficiencies/weapons",
            cls["class"][1]["startingProficiencies"]["weapons"],
        )
        for i in indices:
            item = cls["classFeature"][i]
            require(item["source"] == "XPHB" and item["level"] <= 17, "wrong version")
            put(item["name"], "/classFeature/" + str(i), item)
    row = json.loads((ROOT / "5etools-src/data/actions.json").read_bytes())["action"][
        11
    ]
    require((row["name"], row["source"]) == ("Dodge", "XPHB"), "missing dodge")
    config["rules"]["Dodge"] = {
        "row": row,
        "ref": "5etools-src/data/actions.json#/action/11",
    }


def build_native(root):
    picks = workshop.PICKS + [f"{name}:17:0:0:0:0" for name in PINS]
    printed = party_edition.build(root, picks)
    native = workshop.local_party(printed, root)
    packet = json.loads((native / "packet.json").read_bytes())
    for key, k in packet["selections"].items():
        name = key.split(":")[0]
        if name in CLASSES:
            require(
                (STRENGTH[name] - 10) // 2 == k["profile"]["stat"][0]
                and k["level"] == 17
                and k["identity"] == name,
                "wrong character",
            )
    return native, printed


def seat(parent, native, printed, who):
    files = base.files(parent)
    cfg = json.loads(files["workshop.json"])
    require(
        cfg["picks"][1].split(":")[0] == ("Ref" if who == "Ref" else "Cleric"),
        "wrong parent",
    )
    if who != "Ref":
        old = parent.parent / cfg["native"]
        before = json.loads((old / "packet.json").read_bytes())
        after = json.loads((native / "packet.json").read_bytes())
        for k in workshop.PICKS:
            require(
                before["selections"][k] == after["selections"][k],
                "changed fixed sheet " + k,
            )
        prior = parent.parent / json.loads(files["exit.json"])["parent"]
        binder = base.files(prior)["own-turn-binding.mjs"]
        require(binder.count(old.name.encode()) >= 2, "unbound actor")
        for k in ("actors", "healing"):
            f = f"runtime/standard/tier-adventure-days/trial/{k}.mjs"
            require(
                (old / f).read_bytes() == (native / f).read_bytes(),
                "different actor module",
            )
        files["own-turn-binding.mjs"] = binder.replace(
            old.name.encode(), native.name.encode()
        ).replace(
            b'"./turn_authority.mjs"',
            ('"../' + prior.name + '/turn_authority.mjs"').encode(),
        )
        cfg.update(native=native.name, originalParty=printed.name)
        cfg["picks"][1] = who + ":17:0:0:0:0"
        cfg["strength"][SLOT] = STRENGTH[who]
    source(who, cfg)
    files["workshop.json"] = encode(cfg)
    files["life_guard.mjs"] = (HERE / "life_guard.mjs").read_bytes()
    install(
        files,
        "workshop.mjs",
        [
            (
                "const face=dice.die(20),modifier=member(ctx.actorId).actor.p.prime",
                "const face=exit.extra('dispel/'+ctx.actorId+'/'+ctx.attempt.target,20),modifier=member(ctx.actorId).actor.p.prime",
            ),
            (
                "openParty({members,clock,dice,",
                "openParty({members,clock,dice,currentTurn:a=>session?.currentTurn(a.p.adventureActorId)??null,",
            ),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "import {care}",
                "import {protection} from './life_guard.mjs';\nimport {care}",
            ),
            (
                "const stats=enemyEffects({dice,",
                "const support=protection(c,seed,logAt,speedZero,prone);\n  const stats=enemyEffects({support,dice,",
            ),
            (
                "adapters:[...aid.adapters,",
                "adapters:[...aid.adapters,...support.adapters(aid,simple),",
            ),
            (
                "if(!a.hp&&!a.dead)a.deathSave(dice);",
                "if(!a.hp&&!a.dead)support.death(id);",
            ),
            ("    aid=care(c,{free:", "    aid=care(c,{extra:support.extra,free:"),
            (
                "  return {install,enter,afterAction,sync,",
                "  return {extra:support.extra,install,enter,afterAction,sync,",
            ),
            (
                "()=>dice.die(20)),face=disadvantage",
                "()=>support.extra('vessel/attack',20)),face=disadvantage",
            ),
            (
                "dice.sum(critical?2:1,4)+mod",
                "Array.from({length:critical?2:1},()=>support.extra('vessel/damage',4)).reduce((x,y)=>x+y,mod)",
            ),
            (
                "logAt('initiative-dice',",
                "support.begin(owner());logAt('initiative-dice',",
            ),
        ],
    )
    install(
        files,
        "aftermath_shop.mjs",
        [
            (
                "const die = dice.die(20),",
                "const die = state.extra('medicine/'+id+'/'+target,20),",
            ),
            (
                "() => dice.die(4)",
                "() => state.extra('healing/'+ctx.actorId+'/'+target,4)",
            ),
        ],
    )
    install(
        files,
        "workshop_exit_policy.mjs",
        [
            (
                "Array.from({length:n},()=>dice.die(s))",
                "Array.from({length:n},()=>support.extra('spell-damage/'+s,s))",
            ),
            ("enemyEffects({dice,", "enemyEffects({support,dice,"),
            (
                "function hurt(id,amount,critical=false)",
                "function hurt(id,amount,critical=false,physical=false)",
            ),
            (
                "if(a.hp>0)a.hit(amount,dice);",
                "if(a.hp>0)amount=support.hit(id,amount,physical);",
            ),
            (
                "hurt(id,sum(damageDice)+flat,critical)",
                "hurt(id,sum(damageDice)+flat,critical,true)",
            ),
            (
                "const faces=d(advantage",
                "const draws=support.swing(id,type);const faces=draws('attack',advantage",
            ),
            ("damageDice=hit?d(count*", "damageDice=hit?draws('damage',count*"),
            (
                "disadvantage ||= (!a.hp",
                "disadvantage ||= support.evasive(id);\n    disadvantage ||= (!a.hp",
            ),
            (
                """    const a=member(id).actor,modifier=a.p.save[ability];
    if(ability===DEX&&!a.hp)return {face:null,modifier,dc,success:false};
    const face=dice.die(20);return {face,modifier,dc,success:face+modifier>=dc};""",
                "    return support.save(id,ability,dc);",
            ),
        ],
    )
    return base.seal(parent.parent, files)


def driver():
    body = retry_leave.script()
    old = body["driver.mjs"].decode()
    old = old[: old.index("for (const q of JSON.parse(jobs))")]
    body["driver.mjs"] = (old + (HERE / "life_finish.js.inc").read_text()).encode()
    install(
        body,
        "driver.mjs",
        [
            (
                "const { openWorkshopExit }",
                "const {chooseEnemy}=await load('workshop_exit_policy');\nconst { openWorkshopExit }",
            ),
            (
                "  const begin = start(h);",
                """  const begin=start(h);
  const actors=h.party.actors.map(x=>x.actor);
  assert.equal(new Set(actors).size,4);assert.equal(new Set(actors.map(x=>x.slots)).size,4);
  assert.deepEqual(begin.team.map(x=>x[1]),['Wizard',q.who,'Warlock','Rogue']);""",
            ),
            (
                "    aid(choice);",
                """    spend(find('Lay on Hands'));
    spend(find('Second Wind'));
    spend(find('Rage'));
    aid(choice);""",
            ),
            (
                "if(attempt())move();",
                "if(spell){if(attempt())move();} else spend(find('life-dodge'));",
            ),
            (
                "      h.gm.advance();",
                """      if(t.kind==='enemy-turn') {
        // Only change the order of equally eligible sword targets, never
        // spell selection, target visibility, reach or initiative.
        const normal=chooseEnemy(t.choices);
        const other=q.focus==='second' && normal?.move==='Sword'
           ? t.choices.find(x=>x.move==='Sword' && x.target==='cleric') : undefined;
        h.gm.advance(other??normal);
      } else h.gm.advance();""",
            ),
        ],
    )
    return body


def requests(who, order, count):
    return [
        {
            "day": "4D",
            "mode": "straight",
            "layout": layout,
            "focus": focus,
            "who": who,
            "seed": start + i,
            "control": who == "Ref",
            "blocked": False,
            "plan": order,
        }
        for start in COHORT
        for i in range(count)
        for layout, focus in [("near", "first"), ("near", "second"), ("apart", "first")]
    ]


def confirmation(who):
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
        for start in (31027701, 31946701)
        for i in range(256)
    ]


def prepare(root):
    require(not root.resolve().is_relative_to(ROOT), "outside workspace required")
    parents, _ = retry_local.prepare("4D", root)
    folder = next(iter(parents.values())).parent
    native, printed = build_native(folder)
    batches = {}
    for order in ("care", "mass"):
        for who in NAMES:
            k = order + ("-ref" if who == "Ref" else "-cleric")
            batches[order, who] = seat(parents[k], native, printed, who)
    return batches, base.seal(root, driver()) / "driver.mjs"


def run(root, workers, pilot=False, confirm=False):
    require(
        not root.exists() and not root.resolve().is_relative_to(ROOT),
        "fresh external workspace",
    )
    batches, runner = prepare(root)
    proof = []
    for (order, who), address in batches.items():
        if confirm and order != "mass":
            continue
        items = (
            confirmation(who) if confirm else requests(who, order, 2 if pilot else 64)
        )
        verify_bundle(address, address.name)
        rows = stone_days.jobs(
            [*stone_days.NODE, str(runner), str(address)], items, workers, 2
        )
        verify_bundle(address, address.name)
        require([x["q"] for x in rows] == items, "changed jobs")
        proof.append([order, who, address.name, digest(items), digest(rows)])
        write(root / (order + "-" + who + ".jsonl"), stone_days.lines(rows))
        print(order, who, len(rows), flush=True)
    write(
        root / "life.json",
        encode(
            {
                "program": runner.parent.name,
                "batches": proof,
                "pilot": pilot,
                "rankEligible": False,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--confirm", action="store_true")
    opts = p.parse_args()
    run(opts.out.resolve(), opts.workers, opts.pilot, opts.confirm)
