"""Re-enter the original encounter on a character's actual recovery clock.

No sampled preference, divine rescue, reset of the party, or ranking writer.
"""

import json
import sys
from pathlib import Path

from strength.adventure import (
    aftermath_edition,
    chain_catalog,
    field_edition,
    fungi_edition,
    seagrow_rescue_report,
)
from strength.adventure.aid_edition import seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.departure.routine_runner import load
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
DATA = ROOT / "docs/work-notes/seagrow-rescue-20261218"
RUNTIME = "runtime/standard/"
COMBAT = RUNTIME + "tier-adventure-days/trial/combat.mjs"
ROOM = "adventure/fungi.mjs"
TURNS = "adventure/fungi_turns.mjs"
CLOCK = "adventure/battle_clock.mjs"
ORDER = (
    "variantrules.json",
    "/variantrule/136",
    "917d1c13f073dd635232eb7edcdf73f92366aec5c9470e3e0c520aaa9424e5d5",
)


def evidence():
    rules = {"initiative": ORDER}
    for k in (
        "B6",
        "crystal",
        "ending",
        "Fume Drake",
        "Fire Snake",
        "death save",
        "stable return",
        "unconscious",
        "prone",
        "creature-space",
        "tide",
        "rest",
    ):
        rules[k] = fungi_edition.RECORDS[k]
    for k, (f, q, h) in rules.items():
        require(digest(chain_catalog.read(f, q)) == h, "source changed " + k)
    return {k: h for k, (_, _, h) in rules.items()}


def build(folder, parent):
    folder = folder.resolve()
    field_edition.verify(parent)
    body = aftermath_edition.files(parent)
    body["adventure/fungi_aftercare.mjs"] = (HERE / "fungi_aftercare.mjs").read_bytes()
    install(
        body,
        ROOM,
        [
            (
                "pursuit='hold',response='clear'",
                "aftermath='archive',reroll=false,pursuit='hold',response='clear'",
            ),
            (
                "  const ventFeet=",
                """  need(['archive','wait','fuel'].includes(aftermath)&&typeof reroll==='boolean'&&(!reroll||aftermath!=='archive')&&
         pursuit==='active'&&response==='pull'&&observeUntil===36*HOUR&&gift==='book'&&!snakeStops&&!strict&&proficient,
         'unknown 1B follow-up condition');
  const ventFeet=""",
            ),
            ("fungi:{edition,ventFeet,poison", "fungi:{edition,aftermath,reroll,seed,ventFeet,poison"),
            (
                "while(p.inCombat())p.wait(p.now()+1);",
                """while(p.inCombat())p.wait(trial.referee.registry.delay()??(p.now()+1));
  if(!trial.referee.registry.state().verifiedFinish || p.now()>=36*HOUR)return trial.result();""",
            ),
            (
                """      const hours=new Dice(seed^0x35b2ce7f^Math.imul(ids.indexOf(id)+1,0x6e624eb7)).die(4);
      const when=clock()+hours*HOUR;""",
                """      const existing=registry.ticket(ids.indexOf(id));
      const hours=existing?.hours??new Dice(seed^0x35b2ce7f^Math.imul(ids.indexOf(id)+1,0x6e624eb7)).die(4);
      const origin=existing?.origin??clock();
      const when=origin+hours*HOUR;
      need(when>clock(),'missed recovery during battle');
      if(when>=observeUntil)return false;""",
            ),
            ("{id,hours,origin:clock()}", "{id,hours,origin}"),
            (
                "  if(camp){",
                """  if(p.now()>=36*HOUR-1)return trial.result();
  // Only a new recovery in contact interrupts the original camp plan.
  // Seek the friendly B5 shelter, without advance knowledge of the gift.
  const shelter=trial.referee.registry.follow().pauses.length>0;
  if(camp&&!shelter){""",
            ),
            (
                "      for(const id of traveling)p.restStart(id,'long');",
                """      if(p.now()+8*HOUR>=36*HOUR)return trial.result();
      for(const id of traveling)p.restStart(id,'long');""",
            ),
            (
                "  p.wait(Math.max(p.now(),rise));",
                """  if(trial.result().awakeAt===null) {
    if(rise>=36*HOUR)return trial.result();
    p.wait(Math.max(p.now(),rise));
  }""",
            ),
        ],
    )
    install(
        body,
        TURNS,
        [
            (
                "import {bladeStep}",
                """import {Dice} from './native.mjs';
import {recoveryClock,fallenTarget} from './fungi_aftercare.mjs';
import {bladeStep}""",
            ),
            (
                "fungiRegistry(day,roster,{edition,",
                "fungiRegistry(day,roster,{edition,aftermath,reroll,seed,",
            ),
            ("  function enemyTurn(", (HERE / "fungi_aftercare.inc").read_text() + "\n  function enemyTurn("),
            (
                """    if(!targets.length)return true;
    const t=targets[0];""",
                """    let downed=false;
    if(!targets.length && !drake && predator() && concern()){
      const seen=day.party.flatMap((a,i)=>a.dead?[]:[{i,xy:pc[i],acting:able(a),down:a.hp===0}]);
      const victim=fallenTarget(r.xy,seen);
      if(victim){
        targets.push(fromPC(victim.i));downed=true;
        note({action:'pursue-fallen',actorId:r.id,target:ids[victim.i],from:[...r.xy],observed:seen});
      }
    }
    if(!targets.length)return true;
    const t=targets[0];""",
            ),
            ("return {attacks,reach:gap(r.xy,t.xy)};", "return {attacks,reach:gap(r.xy,t.xy),downed};"),
            (
                "partyPosition:(id,p)=>",
                "schedulePause,nextRecovery:()=>aftermath==='archive'?Infinity:recovery.next(),partyPosition:(id,p)=>",
            ),
            ("options:{rounds:96,reach:30}", "options:{rounds:aftermath==='archive'?96:192,reach:30}"),
            (
                "dispatch:{sceneInitiative:true,onTurn:pcTurn,",
                "dispatch:{sceneInitiative:true,resumeOrder,onTurn:pcTurn,",
            ),
            (
                "if(!day.party.some(able)||released()||!active().length&&openedAt!==null){",
                """if(aftermath!=='archive'&&helpless()&&concern())return false;
          if(!day.party.some(able)||released()||!active().length&&openedAt!==null){""",
            ),
            (
                "        for(const [i,a] of day.party.entries())if(a.hp<=0)",
                "        onWake();\n        for(const [i,a] of day.party.entries())if(a.hp<=0)",
            ),
            (
                "        const events=frame.events;frame=null;return events;",
                "        aftercare();\n        const events=frame.events;frame=null;return events;",
            ),
            (
                "  return Object.freeze({position,",
                """  return Object.freeze({position,delay:()=>delayedUntil,
    ticket:i=>aftermath!=='archive'&&firstFall?recovery.ticket(i):null,
    follow:()=>structuredClone({occurrences,falls,pauses}),""",
            ),
        ],
    )
    install(
        body,
        CLOCK,
        [
            (
                "let edge=Object.freeze({kind:'encounter'",
                "let idle=0,returnDue=null;let edge=Object.freeze({kind:'encounter'",
            ),
            (
                "          const boundary=edge,payments=[],damageStart",
                """          if(returnDue!==null){
            const wake={kind:'recovery',round:edge.round};
            npc.before(wake,now,positions);
            const events=npc.after();
            due=returnDue;returnDue=null;
            const at=npc.nextRecovery();
            if(at<due){returnDue=due;due=at;}
            return {boundary:wake,done:false,result:null,payments:[],damageDecisions:[],timingRef:arena.sourceRef,npcEvents:events};
          }
          const boundary=edge,payments=[],damageStart""",
            ),
            ("const t=start+(edge.round-1)*SIX;", "const t=start+(edge.round-1)*SIX+idle;"),
            (
                "            due=t+offset;must(",
                """            due=t+offset;
            if(edge.kind==='round'&&npc?.schedulePause){
              const jump=npc.schedulePause(now,due);
              must(integer(jump)&&jump>=due,'invalid recovery wake-up');
              idle+=jump-due;due=jump;
            }
            const at=npc?.nextRecovery?.()??Infinity;
            if(at<due){returnDue=due;due=at;}
            must(""",
            ),
        ],
    )
    install(
        body,
        COMBAT,
        [
            (
                "    const order=o.ids.map(i=>[i,initiatives.get(i)]);",
                "    o.resumeOrder?.(initiatives);\n    const order=o.ids.map(i=>[i,initiatives.get(i)]);",
            )
        ],
    )
    inner = RUNTIME + "function-engine.json"
    stamps = json.loads(body[inner])
    require(COMBAT[len(RUNTIME) :] in stamps, "missing battle manifest")
    stamps[COMBAT[len(RUNTIME) :]] = sha(body[COMBAT])
    body[inner] = encode(stamps)
    child = seal(folder, body)
    field_edition.verify(child)
    field_edition.verify(parent)
    return child.name


def sources():
    return [(tag, DATA / sub / "trials.json.gz") for tag, sub in [("primary", ""), ("repeat", "repeat")]]


def inputs():
    records = []
    for tag, f in sources():
        raw = load(f)
        require(
            raw["paths"] == seagrow_rescue_report.EXPECTED and not raw["rankEligible"], "unexpected party"
        )
        for x in raw["rows"]:
            if x["condition"] != "primary" or x["response"] != "pull":
                continue
            records.append(
                dict(
                    panel=tag,
                    **{k: x[k] for k in ("index", "part", "key", "seed", "geometry", "policy", "armor")},
                    old={
                        k: x[k]
                        for k in (
                            "status",
                            "endState",
                            "hp",
                            "rounds",
                            "clock",
                            "positions",
                            "points",
                            "active",
                            "received",
                            "delivered",
                            "opened",
                            "arrows",
                            "refBow",
                            "charge",
                            "woke",
                            "safe",
                        )
                    },
                )
            )
    require(len(records) == 3200, "incomplete paired bank")
    return records


def setup(root, base):
    require(
        not root.resolve().is_relative_to(ROOT) and not base.resolve().is_relative_to(ROOT),
        "external workspace only",
    )
    root = root.resolve()
    root.mkdir()
    pins = evidence()
    paths = {key: build(root, base / name) for key, name in seagrow_rescue_report.EXPECTED.items()}
    spec = dict(paths=paths, refs=pins, records=inputs())
    (root / "openings.json").write_bytes(encode(spec))
    return spec


def run(base, root, workers):
    root = root.resolve()
    spec = setup(root, base.resolve())
    driver = HERE / "seagrow_blackout.mjs"
    tasks = [
        Job(str(i), ("node", "--v8-pool-size=1", str(driver), str(root), str(i), str(workers)), timeout=3300)
        for i in range(workers)
    ]
    failures = []
    for job in run_jobs(tasks, workers):
        if job.error or job.exitcode or job.timed_out:
            failures.append((job.key, job.error, job.stderr.decode(errors="replace")[-350:]))
    require(not failures, str(failures[:2]))
    print(len(spec["records"]), "matched openings")


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
