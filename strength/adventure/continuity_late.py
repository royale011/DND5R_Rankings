"""The level 19 skirmish is still a gap. Meter what the verified approach changes on each side."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import continuity_trials as initial
from .chain_catalog import require
from .continuity_edition import HERE, LATER, install, opened, seal
from .grid_policy import MODES
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

PLANS = ("legacy", "current", "wounds")


def edition(out, base, timed=True):
    files = opened(base)
    files["adventure/retry_rules.mjs"] = (ROOT / "strength/adventure/retry_rules.mjs").read_bytes()
    for name in ("continuity_upgrade.mjs", "continuity_later.mjs"):
        files["adventure/" + name] = (HERE / name).read_bytes()
    install(
        files,
        LATER,
        [
            (
                "export function openReseal(options={}) {",
                "import {promote} from './continuity_upgrade.mjs';\nexport function openReseal(options={},prior=null) {",
            ),
            (
                "  fighter.wind-=2;wizard.slots[0]--;wizard.used.add('recovery');",
                """  const changes=prior?promote(prior.record,prior.mode,party,inventory):[];
  if(!prior){fighter.wind-=2;wizard.slots[0]--;wizard.used.add('recovery');}""",
            ),
            ("return Object.freeze({party,seat:", "return Object.freeze({party,changes,seat:"),
        ],
    )
    if timed:
        files["adventure/continuity_tape.mjs"] = (HERE / "continuity_tape.mjs").read_bytes()
        files["adventure/outpost_gate.mjs"] = (ROOT / "strength/adventure/outpost_gate.mjs").read_bytes()
        install(
            files,
            LATER,
            [
                ("import {Dice} from './native.mjs';", "import {tape} from './continuity_tape.mjs';"),
                ("const dice=new Dice(seed)", "const dice=tape(seed)"),
                ("{party,changes,seat:", "{party,changes,throws:dice.record,seat:"),
                ("const deathSave=id=>{", "const deathSave=id=>{dice.begin('death',id);"),
                (
                    "const modifier=a.p.mod[skill]",
                    "dice.begin('check',id,skill);const modifier=a.p.mod[skill]",
                ),
                (
                    "apply(){const m=member('Fighter'),quote=",
                    "apply(){dice.begin('wind','Fighter');const m=member('Fighter'),quote=",
                ),
                (
                    "const roll=dice.die(20),total=roll+a.p.stat[1]",
                    "dice.begin('anchor',anchor,id);const roll=dice.die(20),total=roll+a.p.stat[1]",
                ),
                ("damagePC(id,dice.sum(4,8)", "damagePC(id,dice.begin('recoil',anchor,id).sum(4,8)"),
                ("damagePC(id,dice.sum(20,6)", "damagePC(id,dice.begin('collapse',id).sum(20,6)"),
                (
                    "roll=dice.die(20),total=roll+a.p.save[4]-2*a.exhaust,raw=dice.sum(6,6)",
                    "roll=dice.begin('glyph',ctx.actorId).die(20),total=roll+a.p.save[4]-2*a.exhaust,raw=dice.sum(6,6)",
                ),
                (
                    "const roll=dice.die(20),total=roll+a.p.save[4]",
                    "const roll=dice.begin('howl',ctx.actorId).die(20),total=roll+a.p.save[4]",
                ),
                ("hours=dice.die(4)", "hours=dice.begin('wake',id).die(4)"),
            ],
        )
        install(
            files,
            "adventure/reseal_encounter.mjs",
            [
                ("score:dice.die(20)+member(id)", "score:dice.begin('initiative',id).die(20)+member(id)"),
                ("score:dice.die(20)+5", "score:dice.begin('initiative','Kas').die(20)+5"),
                (
                    "const score=dice.die(20)+member(id)",
                    "const score=dice.begin('initiative',id).die(20)+member(id)",
                ),
                ("const {index}=ctx.attempt;", "const {index}=ctx.attempt;if(!index)dice.turn++;"),
                (
                    "function sword(id,riposte=false){",
                    "function sword(id,riposte=false,move='action'){dice.begin(riposte?'parry':move,id);",
                ),
                ("legendary-=2;sword(id);", "legendary-=2;sword(id,false,'legendary');"),
                (
                    "const a=member(target).actor, roll=dice.die(20)",
                    "const a=member(target).actor, roll=dice.begin('glare',target).die(20)",
                ),
                (
                    "const fear=frightened.has(id), roll=",
                    "dice.begin('strike',id,i);const fear=frightened.has(id), roll=",
                ),
                ("dart=dice.die(4)+1", "dart=dice.begin('missile',ctx.actorId).die(4)+1"),
            ],
        )
        install(
            files,
            "adventure/continuity_later.mjs",
            [("return {key:q.key,seed:", "return {rolls:s.throws(),key:q.key,seed:")],
        )
        install(
            files,
            "adventure/reseal_encounter.mjs",
            [
                ("const frightened=new Set();", "const frightened=new Set(),chances=[];"),
                (
                    "      schedule(clock()+1,'kas-legendary'",
                    """      // Observation only, after a death save and before this PC's action.
      if(hp>0 && hp<=50 && !yielded && saw(id) && distance(id)<=30)
        chances.push([id,clock(),hp,distance(id),a.hp]);
      schedule(clock()+1,'kas-legendary'""",
                ),
                (
                    "state:()=>({hp,zone,yielded",
                    "chances:()=>structuredClone(chances),state:()=>({hp,zone,yielded",
                ),
            ],
        )
        install(
            files,
            LATER,
            [("party,changes,throws:dice.record,", "party,changes,throws:dice.record,chances:kas.chances,")],
        )
        install(
            files,
            "adventure/continuity_later.mjs",
            [
                (
                    "return {rolls:s.throws(),",
                    """const edge=r.notes.filter(e=>e.kind==='Kas-damage'&&e.after<=50)
    .map(e=>[e.id,e.at,e.before,e.after,e.type,e.amount]);
  return {chances:s.chances(),edge,finalHP:r.Kas.hp,rolls:s.throws(),""",
                )
            ],
        )
    return seal(out, files)


def handoff(r):
    require(
        r["spec"]["cohort"] == "same"
        and r["reached"]
        and r["through"]
        and len(r["arrived"]) == 4
        and set(r["secret"]) == set(r["end"]) == {k[0] for k in r["arrived"]}
        and not r["broken"]
        and all(v[1] == r["scoreAt"] for v in r["arrived"]),
        "need a full route before comparing advancement",
    )
    return {
        "origin": "4E-18",
        "completed": True,
        "after": "Carapace-Ridge",
        "at": r["scoreAt"],
        "armor": r["armor"],
        "secret": True,
        "opening": r["initial"],
        "balances": r["end"],
        "kit": r["kits"],
        "rankEligible": False,
    }


def cases(rows):
    # Charge once per distinct balance and seed. Equal outcomes or equal total
    # HP alone do not justify reuse. Keep all clock and handoff witnesses.
    unique = {}
    for r in rows:
        if not r["reached"]:
            continue
        record = handoff(r)
        seed = r["q"]["seed"]
        for mode in PLANS:
            k = digest([seed, mode, record if mode != "legacy" else None])
            if k not in unique:
                unique[k] = {
                    "key": k,
                    "seed": seed,
                    "mode": mode,
                    "record": record if mode != "legacy" else None,
                }
    return list(unique.values())


def spare(out, source):
    """An announced nonlethal melee finish. No speech while unconscious."""
    files = opened(source)
    install(
        files,
        "adventure/reseal_encounter.mjs",
        [
            ("let hp=top,", "let unconscious=false;let hp=top,"),
            ("const visible=id=>saw(id)?", "const visible=id=>!unconscious&&saw(id)?"),
            (
                "const before=hp;hp=Math.max(0,hp-amount);",
                """const before=hp;
    const knocked=amount>=hp && hp>0 && type==='piercing' && detail.magic &&
      (id==='Fighter'||id==='Rogue') && distance(id)<=5;
    hp=knocked?1:Math.max(0,hp-amount);
    if(knocked){unconscious=true;note('spared',{id,before,amount,after:hp});}""",
            ),
            ("if(hp>0&&hp<=25&&!pleaPending", "if(!unconscious&&hp>0&&hp<=25&&!pleaPending"),
            ("const audience=hp>0?ids.filter", "const audience=hp>0&&!unconscious?ids.filter"),
            ("speaks:hp>0", "speaks:hp>0&&!unconscious"),
            (
                "if(!fight||yielded||hp<=0||legendary<2)",
                "if(!fight||unconscious||yielded||hp<=0||legendary<2)",
            ),
            ("if(hp>0 && hp<=50 && !yielded", "if(!unconscious && hp>0 && hp<=50 && !yielded"),
            ("i<ctx.attempt.count&&hp>0&&able(id)", "i<ctx.attempt.count&&hp>0&&!unconscious&&able(id)"),
            (
                "    parry=true;legendary=3;frightened.clear();",
                """    if(unconscious){
      need(before===1 && hp===21,'unproved wake');
      unconscious=false;note('awoke',{before,after:hp});
      // Conditional interpretation only. With no intervening radiant
      // damage Kas regenerates. This is the first moment he can speak.
      pleaPending=true;schedule(clock(),'Kas-pleads',{},ref('secret'));return;
    }
    parry=true;legendary=3;frightened.clear();""",
            ),
        ],
    )
    install(
        files,
        "adventure/continuity_later.mjs",
        [
            (
                "return {chances:s.chances()",
                """const mercy=r.notes.filter(e=>e.kind==='spared'||e.kind==='awoke'||e.kind==='Kas-spoke')
    .map(e=>[e.kind,e.at,e.id??null,e.before??null,e.after??null,e.listeners??[]]);
  return {mercy,chances:s.chances()""",
            )
        ],
    )
    return seal(out, files)


def run(root, arrivals, out, n, timed=True, nonlethal=False):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, arrivals, out)) and 1 <= n <= 16,
        "external folders",
    )
    out.mkdir()
    meta = json.loads((arrivals / "manifest.json").read_bytes())
    base = root / "reseal" / meta["parents"]["reseal"]
    verify_bundle(base, base.name)
    p = edition(out, base, timed)
    if nonlethal:
        p = spare(out, p)
    data = []
    for mode in MODES:
        tag = "same-" + mode
        a = json.loads(gzip.decompress((arrivals / (tag + ".gz")).read_bytes()))
        require(
            digest(a) == meta["files"][tag] and [r["q"] for r in a] == initial.questions("same"),
            "missing arrival",
        )
        data += a
    qs = cases(data)
    print("cases", len(qs), p.name, flush=True)
    for i in range(0, len(qs), 192):
        batch = qs[i : i + 192]
        a = jobs([*NODE, str(p / "adventure/continuity_later.mjs")], batch, n, 2)
        require([b["key"] for b in batch] == [v["key"] for v in a], "wrong relay")
        (out / (str(i) + ".gz")).write_bytes(gzip.compress(encode(a), mtime=0))
        print(i, len(a), sum(v["sealed"] for v in a), sum(v["informed"] for v in a), flush=True)
    verify_bundle(p, p.name)
    (out / "program").write_text(p.name)


if __name__ == "__main__":
    require(sys.argv[5:] in ([], ["--sequential"], ["--spare"]), "invalid comparison")
    run(
        *map(Path, sys.argv[1:4]),
        int(sys.argv[4]),
        "--sequential" not in sys.argv[5:],
        "--spare" in sys.argv[5:],
    )
