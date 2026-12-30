"""Confirm the report, the illusion, a reachable latch and the unique receipt in order."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import road_drivers, road_probe, road_report
from . import road_edition as ed
from .captive_report import data
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent


def build(root, kind):
    files = opened(road_probe.plan(root, kind))
    files["adventure/report_contact.mjs"] = (HERE / "report_contact.mjs").read_bytes()
    change(
        files,
        "adventure/road_pair.mjs",
        [
            (
                "import {distance,EPS}",
                "import {relay} from './report_contact.mjs';\nimport {distance,EPS}",
            ),
            (
                "r.hasDirections=true;",
                "r.hasDirections=true;r.discovery={at:clock(),topic:'apparent barrel',witness:r.id};",
            ),
            (
                "hand.directions={at:clock(),from:r.id};",
                """hand.directions=relay({claim:r.discovery,from:r.id,to:hand.id,channel:'voice',at:clock(),
        canSend:stock.inventory.forActor(r.id).read().canSpeak,canReceive:!hand.actor.dead&&hand.actor.hp>0,understood:true});
      assert.ok(hand.directions);""",
            ),
        ],
    )
    change(
        files,
        ed.TURNS,
        [
            (
                "import {readFileSync}",
                "import {inspect,recognize,usable} from './report_contact.mjs';\nimport {readFileSync}",
            ),
            (
                "     k.search.add('cask');\n     return {rank,interaction:'probe apparent barrel',",
                """     const observed=recognize({actor:r.id,at:clock(),report:r.directions,paid:true,contact:true,sawPassage:visible(r,image)});
     if(observed){k.search.add('recognized-image');r.observedImage=observed;}
     else abandon(r,'no visible passage');
     return {rank,interaction:'probe apparent barrel',recognized:!!observed,located:false,""",
            ),
            (
                "   if(r.verifyByContact)list.push",
                """   if(r.observedImage&&!k.search.has('cask')){
      list.push({kind:'inspect-lid',label:'确认影像后物件的位置和开口'});return list;
   }
   if(r.verifyByContact)list.push""",
            ),
            (
                "  if(choice.kind==='hand-open'&&r.id==='rogue'){",
                """  if(choice.kind==='inspect-lid'){
   const point=geometry.points.cask;
   const lid={xy:point,width:1,bodyWidth:1,height:1,area:'treasure'};
   const aim=inspect({actor:r.id,at:clock(),recognition:r.observedImage,visible:visible(r,lid),
     clear:structuralSight(r,lid),point,from:r.xy});
   // D33: no on-screen affordance before getting sight of
   // the real latch. This observation does not consume a second Study check.
   if(!aim){abandon(r,'no observable latch');return false;}
   k.search.add('cask');
   r.locatedAt=aim.at;
   return mapAction(r,{kind:'hand-open'},budget);
  }
  if(choice.kind==='hand-open'&&r.id==='rogue'){""",
            ),
            (
                "   let hand=effects.current('Mage Hand').find(e=>e.caster===r);",
                """   let hand=effects.current('Mage Hand').find(e=>e.caster===r);
   const physical={xy:target,area:'treasure',height:1,width:1,bodyWidth:1};
   const aim=inspect({actor:r.id,at:clock(),recognition:r.observedImage??recognize({actor:r.id,at:clock(),alreadyIdentified:true}),
        visible:visible(r,physical),clear:structuralSight(r,physical),point:target,from:r.xy});
   // This specific cask is unlocked in the source-bound local route.
   // A blocked control only changes the latch. It does not change what
   // the characters were told or let them know the answer ahead of time.
   const operation={actor:r.id,at:clock(),aim,open:mapOpened,locked:process.env.D33_LATCH==='locked',phase:opening?'open':'take',
        hand:hand?{owner:hand.caster.id,until:hand.until,reach:distance(hand.point,r.xy)}:null,
        canCast:spellReady(r.pc,'Mage Hand'),clear:structuralSight(r,physical),quantity:loose?.map.quantity??null,
        weight:loose?.map.lb??null,free:!!stock.inventory.forActor(r.id).read().freeHand};
   if(!usable(operation)){
     if(!aim||!opening||!operation.locked){missing('Object interaction no longer verified');return false;}
     // This control is only run where contact has already produced the hand.
     need(hand&&hand.until>clock()&&distance(hand.point,target)<EPS,'latch control requires the paid probe');
     own(r,'control Mage Hand',ref('Mage Hand'),()=>({interaction:'locked lid',opened:false,feet:0,operation}));
     abandon(r,'locked lid');return true;
   }""",
            ),
            (
                "return {createdAt:target,interaction:opening?",
                "return {createdAt:target,operation,interaction:opening?",
            ),
            (
                "return {interaction:'open unlocked cask',feet:step};",
                "return {interaction:'open unlocked cask',operation,feet:step};",
            ),
            (
                "const trip={itemId:map.id,handFrom:start",
                "const trip={operation,itemId:map.id,handFrom:start",
            ),
        ],
    )
    return seal(root / "units", files)


def before():
    return {
        (x["name"], x["key"]): json.loads(x["payload"])
        for x in data(road_report.PUBLIC / "receipts.csv.gz")
        if x["name"] in ("probe", "touch", "field", "clear")
    }


def trials():
    old = before()
    for kind in ["probe", "touch"]:
        for s in road_probe.subjects(kind):
            witness = old[kind, digest(s)]
            if any(
                e.get("interaction") == "probe apparent barrel"
                for e in witness["examination"]["track"]
            ):
                yield kind, s, "locked"
            yield kind, s, "ordinary"


def play(root, n):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()),
        "external only",
    )
    out = root / "cask"
    out.mkdir(parents=True, exist_ok=True)
    versions = {k: build(root, k) for k in ("probe", "touch")}
    scripts = {
        k: road_drivers.materialize(root, "field" if k == "probe" else "team")
        for k in versions
    }
    pending = {}
    for kind, s, latch in trials():
        key = digest([kind, s, latch])
        pre = dict(
            spec=s,
            kind=kind,
            latch=latch,
            runner=digest(scripts[kind].read_text()),
            program=versions[kind].name,
            rankEligible=False,
        )
        path = out / (key + ".json")
        if path.exists():
            old = json.loads(path.read_bytes())
            require(all(old[z] == pre[z] for z in pre), "old case")
            continue
        job = Job(
            key,
            [
                "node",
                "--v8-pool-size=1",
                str(scripts[kind]),
                str(versions[kind]),
                json.dumps(s),
            ],
            env={
                "D33_LATCH": latch,
                "UV_THREADPOOL_SIZE": "1",
                "CONTACT_CONTROL": "continue",
            },
            timeout=660,
        )
        pending[key] = job, pre, path
    jobs = [v[0] for v in pending.values()]
    print("started", len(jobs), flush=True)
    for i in range(0, len(jobs), n):
        failed = []
        for result in run_jobs(jobs[i : i + n], n):
            _, expect, path = pending[result.key]
            if (
                result.error
                or result.exitcode
                or result.timed_out
                or result.stdout_truncated
            ):
                failed.append(
                    [
                        result.key,
                        result.exitcode,
                        result.error,
                        result.stdout_truncated,
                        result.stderr.decode(errors="replace")[:1050],
                    ]
                )
                continue
            value = json.loads(result.stdout)
            require(
                value["spec"] == expect["spec"] and value["rankEligible"] is False,
                "wrong case",
            )
            with path.open("xb") as f:
                f.write(encode(value | expect))
        print(i, len(failed), failed[:1], flush=True)
        require(not failed, "first error " + str(failed[:1]))


if __name__ == "__main__":
    play(Path(sys.argv[1]), int(sys.argv[2]))
