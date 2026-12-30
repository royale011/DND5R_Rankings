"""1B withdrawal experiment. Build only from the verified open crossing trace."""

import json
import sys
from functools import lru_cache
from pathlib import Path

from strength.adventure import aftermath_edition as source
from strength.adventure import burden_sheets as loadout
from strength.adventure import chain_catalog, field_edition, seagrow_check
from strength.adventure.aid_edition import seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.departure.routine_runner import load
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
OLD = ROOT / "docs/work-notes/seagrow-20261218"
RAW = OLD / "crossing.json.gz"
PRIOR = "c29b58efeda1c0fe2f4363886ef78e9e336ccfb94c080787982ce761abcb403d"
SEAT = (
    "fc0934777549f46e3d047e595fe39634be056fcad37595279f9f0c6373f0e375",
    "7788fb0a5ab435c0fb3be576b82dc6f7fe36dcf9e51e071574637e5e8e4aaf09",
)
ROOM = "adventure/fungi.mjs"
TURNS = "adventure/fungi_turns.mjs"
ROLES = ("regular", "translation", "reference")
MODES = ("clear", "pull", "cover", "normal")


@lru_cache(None)
def rules():
    manifest = json.loads((HERE / "fungi_rescue_rules.json").read_bytes())
    for name, (f, q, code) in manifest.items():
        entry = chain_catalog.read(f, q)
        require(
            entry["name"] == name and entry["source"] == "XPHB" and digest(entry) == code,
            "changed rule " + name,
        )
    return {
        n: dict(ref="5etools-src/data/" + f + "#" + q, sha256=code) for n, (f, q, code) in manifest.items()
    }


def bind_control(body, binding):
    # Extend only this local build with the verified second-level profile.
    require(source.PINS.get(2, SEAT) == SEAT, "replacement version drift")
    # Use the ordinary-seat implementation with the local second-level
    # profile only while building this derived packet.
    from unittest.mock import patch

    with patch.dict(source.PINS, {2: SEAT}):
        pick, sel, _ = source.ordinary(body, 2, slot="wizard")
    gear = loadout.kit("Ref", 2)
    require(
        gear["baseAC"] == sel["profile"]["ac"] == 16
        and sel["profile"]["hp"] == 14
        and gear["armor"] == "Scale Mail"
        and gear["training"] == ["medium"],
        "ordinary defense drift",
    )
    original = binding["picks"]["2"][0]
    binding["picks"]["2"][0] = pick
    binding["qualified"][pick] = dict(
        profileRef=sel["sourceId"],
        profileSha256=digest(sel["profile"]),
        armor=gear["armor"],
        shield=False,
        bookRef=None,
        classRefs=[],
        originRefs=[],
        wizardFocusGrants=[],
        types=binding["qualified"][original]["types"],
        modifiers=[],
    )
    binding["ordinaryKit"] = gear
    del binding["qualified"][original]
    install(
        body,
        ROOM,
        [
            ("stock={arrows:20}", "stock={arrows:20,reserve:20}"),
            (
                "if(i===0){kit.pouch=lend(id,'Component Pouch');entities.push(holds('spellbook',id));}",
                """if(i===0)for(const item of ['ref-dagger','ref-bow','ref-arrows','ref-quiver','ref-spear','ref-pack'])entities.push(holds(item,id));""",
            ),
            (
                "['spellbook',{type:'book',strongWhack:false}]",
                """['ref-dagger',{type:'weapon',strongWhack:false}],['ref-bow',{type:'weapon',strongWhack:false}]""",
            ),
            ("if(armor)doOne(w,opt(w,'self-mage-armor'));", "need(!armor,'no spell on substitute');"),
            (
                "spellbook:{holder:held('spellbook'),sourceRef:selected(picks[level][0]).bookRef}",
                "spellbook:null",
            ),
            (
                "if(q.armor)kit.armor=lend(id,q.armor,`${id}-armor`);",
                """if(i===0){kit.armor='wizard-armor';entities.push(holds(kit.armor,id));}
            else if(q.armor)kit.armor=lend(id,q.armor,`${id}-armor`);""",
            ),
            ("['Component Pouch',{type:'component-pouch',strongWhack:false}],", ""),
            ("focus||held('Component Pouch')===id&&free", "focus"),
            ("componentPouch:held('Component Pouch')===id", "componentPouch:false"),
            ("readableBook:()=>id==='wizard'&&held('spellbook')===id", "readableBook:()=>false"),
        ],
    )


def verify_kit(data, sub):
    names = {
        "cleric-armor": "Breastplate",
        "Shield": "Shield",
        "warlock-armor": "Leather Armor",
        "rogue-armor": "Leather Armor",
        "Shortbow": "Shortbow",
        "Rapier": "Rapier",
        "Arrows (20)": "Arrows (20)",
        "crowbar": "Crowbar",
        "supplies": None,
    }
    if sub:
        names.update(
            {
                "ref-bow": "Shortbow",
                "ref-dagger": "Dagger",
                "ref-spear": "Spear",
                "wizard-armor": "Scale Mail",
                "ref-arrows": "Arrows (20)",
                "ref-quiver": "Quiver",
                "ref-pack": "Explorer's Pack",
            }
        )
    else:
        names.update({"Component Pouch": "Component Pouch", "spellbook": "Spellbook"})
    weights = {k: loadout.item(v)["hundredths"] if v else 0 for k, v in names.items()}
    pockets = [0, 0, 0, 0]
    if sub:
        kit = data["ordinaryKit"]
        pockets[0] = kit["load100"] - sum(
            weights[k] for k in weights if k.startswith("ref-") or k == "wizard-armor"
        )
        require(
            pockets[0] == 2 * kit["coins"] + loadout.item("Traveler's Clothes")["hundredths"],
            "unmatched kit",
        )
    # The existing witnessed expedition loans (not class-start packages)
    # define this escorted cave arm on all four seats.
    strength = [
        loadout.attributes(c, 2)[0] for c in ["Ref" if sub else "Wizard", "Cleric", "Warlock", "Rogue"]
    ]
    data["extraction"] = dict(
        weights=weights, pockets=pockets, body=[x * 100 for x in loadout.MASS], strength=strength
    )
    for item in ("Scale Mail", "Dagger", "Shortbow", "Spear"):
        q = loadout.item(item)
        data["refs"][item] = dict(ref=q["ref"], sha256=q["hash"])


def bind_scene(body):
    install(
        body, "adventure/fungi_blade.mjs", [("w.name === 'Rapier'", "['Rapier','Dagger'].includes(w.name)")]
    )
    install(
        body,
        ROOM,
        [
            (
                "const point=id=>['b6','vent'].includes(place(id)?.at)&&registry?",
                "const point=id=>(['b6','vent'].includes(place(id)?.at)||s?.nativeActive&&place(id)?.at==='threshold')&&registry?",
            ),
            (
                "pursuit='hold',observeUntil",
                "pursuit='hold',response='clear',strict=false,snakeStops=false,proficient=true,observeUntil",
            ),
            (
                "  const ventFeet=",
                """  need(['clear','pull','cover','normal'].includes(response)&&level===2&&
        [strict,snakeStops,proficient].every(k=>typeof k==='boolean'),'unsupported extraction');
  const ventFeet=""",
            ),
            (
                "stock,equipment,blockage,restAllowed,",
                "stock,equipment,blockage,restAllowed,response,strict,snakeStops,proficient,",
            ),
            (
                "registry.state().verifiedFinish&&!registry.state().active.length;",
                "registry.state().verifiedFinish&&(!registry.state().active.length||registry.state().released);",
            ),
            (
                "!['b6','vent'].includes(at(id))||a.dead",
                "!['b6','vent','threshold'].includes(at(id))||a.dead",
            ),
            (
                "actor(id).stable&&['b6','vent'].includes(at(id))",
                "actor(id).stable&&['b6','vent','threshold'].includes(at(id))",
            ),
            (
                "if(p.view(leader).observation.visible.b6?.crystal!=='shattered'||!p.view(leader).observation.visible.leaveB6)return trial.result();",
                """if(!p.view(leader).observation.visible.safeDeparture)return trial.result();""",
            ),
            (
                "return {at:z,point:point(actorId)",
                "return {safeDeparture:clearRoom(),at:z,point:point(actorId)",
            ),
            (
                "if(atVent.length&&!groupWalk('b6',atVent)||!groupWalk('threshold'))return trial.result();",
                """if(atVent.length&&!groupWalk('b6',atVent))return trial.result();
    const atCave=traveling.filter(id=>p.view(id).observation.visible.at==='b6');
    if(atCave.length&&!groupWalk('threshold',atCave))return trial.result();
    if(traveling.some(id=>p.view(id).observation.visible.at!=='threshold'))return trial.result();""",
            ),
        ],
    )
    install(
        body,
        TURNS,
        [
            (
                "import {crossing}",
                """import {bladeStep} from './fungi_blade.mjs';
import {transport} from './burden_move.mjs';
import {path,checkMove,threshold,across,intention,range} from './fungi_retreat.mjs';
import {crossing}""",
            ),
            (
                "onClear,sourceStatus,blockage}",
                "onClear,sourceStatus,blockage,response,strict,snakeStops,proficient}",
            ),
            ("  function pcTurn(", (HERE / "fungi_retreat.inc").read_text() + "\n  function pcTurn("),
            ("    frame.movement=a.p.speed;", "    frame.legs=0;frame.movement=a.p.speed;"),
            (
                "      const view=turnView(i),candidates=",
                "      if(extract())releaseStale();\n      const view=turnView(i),candidates=",
            ),
            (
                "note({action:'pc-decision',actorId:id,observation:view,decision});",
                "note({action:extract()?'candidate-before-withdrawal':'pc-decision',actorId:id,observation:view,decision});",
            ),
            (
                "      if(decision.kind==='wait')break;",
                """      if(extract()&&active().length&&decision.kind!=='stand'&&
             !(decision.kind==='cast'&&decision.spell==='Healing Word')){
        need(count<11,'withdrawal did not converge');
        if(!decideExit(i,view))break;
        continue;
      }
      if(decision.kind==='wait'){refAttack(i,view);break;}""",
            ),
            (
                "if(!day.party.some(able)||!active().length&&openedAt!==null)",
                "if(!day.party.some(able)||released()||!active().length&&openedAt!==null)",
            ),
            (
                "state:()=>({started,openedAt,rounds:",
                "state:()=>({released:released(),extraction:evacuations.slice(),started,openedAt,rounds:",
            ),
            ("at===(atVent.has(id)?VENT:B6)", "at===(corridor(id)?'threshold':atVent.has(id)?VENT:B6)"),
            (
                "p.some(q=>q.id===r.id&&q.at===B6)",
                "p.some(q=>q.id===r.id&&q.at===(threshold(r.xy)?'threshold':B6))",
            ),
            (
                "    enemyMove(r,t,drake&&r.charged?10:5);",
                """    const beforeMove=[...r.xy], events=frame.events.length;
    enemyMove(r,t,drake&&r.charged?10:5);
    if(extract() && (drake||snakeStops) && r.xy[0]<0) {
      // Clip the first segment that would take this enemy beyond the cave.
      const route=frame.events[events]?.detail;
      need(route?.action==='movement','unpaid enemy step');
      const a=route.via?.[0]>=0?route.via:beforeMove;
      const b=route.via?.[0]<0?route.via:r.xy;
      const end=[0,a[1]+(b[1]-a[1])*a[0]/(a[0]-b[0])];
      const cost=(a===beforeMove?0:gap(a,beforeMove))+gap(a,end)+(route.extra??0);
      r.xy=gap(end,t.xy)>=5-1e-7&&victims().every(u=>u.id===r.id||gap(u.xy,end)>=5-1e-7)?end:beforeMove;
      frame.events.splice(events);
      if(r.xy!==beforeMove) note({action:'stop-at-lip',actorId:r.id,from:beforeMove,to:r.xy,feet:cost,limit:route.limit});
    }
    if(extract()&&threshold(r.xy)!==threshold(beforeMove)){
      need(!drake&&!snakeStops,'pursuit past forbidden boundary');
      const prev=threshold(beforeMove)?'threshold':B6;
      emit([transfer(prev,threshold(r.xy)?'threshold':B6,r.id,projected)],{action:'pursuing-snake',actorId:r.id});
    }""",
            ),
        ],
    )


def build(root, base, role):
    require(role in ROLES and not root.resolve().is_relative_to(ROOT), "only independent source tests")
    require(sha(RAW.read_bytes()) == PRIOR, "changed prior experiment")
    manifest = load(RAW)
    parent = base / "crossing" / manifest["paths"][role if role != "reference" else "regular"]
    field_edition.verify(parent)
    body = source.files(parent)
    data = json.loads(body["adventure/fungi-binding.json"])
    require(data["assignment"] == ("regular" if role == "reference" else role), "wrong input")
    data["refs"].update(rules())
    require(data["spells"]["Healing Word"]["components"] == {"v": True}, "unexpected somatic cost")
    p = json.loads(body["packet.json"])
    require(
        any(
            x["sourceId"] == "XPHB:" + data["refs"]["Cunning Action"]["ref"]
            for x in p["selections"][data["picks"]["2"][3]]["classFeatures"]
        ),
        "missing rogue authority",
    )
    if role == "reference":
        bind_control(body, data)
    verify_kit(data, role == "reference")
    body["adventure/fungi-binding.json"] = encode(data)
    body["adventure/fungi_retreat.mjs"] = (HERE / "fungi_retreat.mjs").read_bytes()
    body["adventure/burden_move.mjs"] = (source.HERE / "burden_move.mjs").read_bytes()
    bind_scene(body)
    dest = seal(root, body)
    field_edition.verify(parent)
    field_edition.verify(dest)
    return dest.name


def assemble(root, base):
    root.mkdir()
    paths = {r: build(root, base, r) for r in ROLES}
    (root / "folders.json").write_bytes(encode(paths))
    return paths


def scenarios():
    rows = load(seagrow_check.INPUT)["results"]
    old = load(RAW)["results"]
    require(sum(r["pursuit"] == "active" for r in rows) == 2048, "unexpected roster")
    cases = []
    for cell in old:
        i = cell["index"]
        x = rows[i]
        if x["pursuit"] != "active":
            continue
        ids = [x["key"]]
        if x["key"] == "regular" and not x["armor"]:
            ids.append("reference")
        for role in ids:
            seed = x["seed"]
            sample = seed - (7051741 if x["part"] == 1 else 82013849)
            require(0 <= sample < 64, "unknown seed range")
            for response in MODES:
                conditions = ["primary"]
                if response == "normal" and sample < 16:
                    conditions.extend(["limit", "room"])
                if role == "reference" and response == "normal":
                    conditions.append("untrained")
                for condition in conditions:
                    cases.append(
                        dict(
                            index=i,
                            part=x["part"],
                            key=role,
                            seed=seed,
                            geometry=x["geometry"],
                            policy=x["policy"],
                            armor=x["armor"],
                            response=response,
                            condition=condition,
                            strict=condition == "limit",
                            snakeStops=condition == "room",
                            proficient=condition != "untrained",
                        )
                    )
    require(len(cases) == 12032, "wrong number of paired trials")
    return cases


def fresh():
    """Two further 16-seed blocks; never pick a policy per subject or outcome."""
    result = []
    old = scenarios()
    known = {c["seed"] for c in old}
    for case in old:
        if case["condition"] != "primary":
            continue
        block = case["part"] - 1
        offset = case["seed"] - (7051741, 82013849)[block]
        if offset < 16:
            seed = (152395987, 170613991)[block] + offset
            require(seed not in known, "not an independent opening")
            result.append(dict(case, seed=seed))
    require(len(result) == 2560 and len({r["seed"] for r in result}) == 32, "wrong repeat")
    return result


def run(base, root, workers, repeat=False):
    root = root.resolve()
    require(not root.is_relative_to(ROOT), "external scratch only")
    paths = assemble(root, base)
    cases = fresh() if repeat else scenarios()
    driver = HERE / "seagrow_response.mjs"
    (root / "targets.json").write_bytes(encode(dict(paths=paths, cases=cases)))
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(driver), str(root), str(i), str(workers)), timeout=3600)
        for i in range(workers)
    ]
    failures = []
    for task in run_jobs(tasks, workers):
        if task.error or task.exitcode or task.timed_out:
            failures.append([task.key, task.error, task.stderr.decode(errors="replace")[-450:]])
    require(not failures, str(failures[:3]))
    print(len(cases), "replays complete")


if __name__ == "__main__":
    require(len(sys.argv) == 4 or len(sys.argv) == 5 and sys.argv[4] == "--repeat", "unknown arm")
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]), len(sys.argv) == 5)
