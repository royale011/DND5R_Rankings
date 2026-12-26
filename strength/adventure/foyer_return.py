"""Reconsider the west route once at the original fork. No encounter or clock resets."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import pantry_report, pantry_trial
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

OPTIONS = {
    "search": "roll",
    "decline": "pass",
    "risk": "west",
    "workers": "west",
    "alarm": "west",
    "undisturbed": "west",
}


def build(root):
    previous = pantry_trial.variant(root)
    require(previous.name == pantry_report.REPLAY, "different movement")
    files = opened(previous)
    turn = pantry_trial.TURN
    change(
        files,
        turn,
        [
            (
                " const corridor=passage!=='east'?",
                """ const pivot=process.env.D33_RECONSIDER;
 need(['search','decline','risk','workers','alarm','undisturbed'].includes(pivot),'unregistered branch');
 const west=""",
            ),
            (
                "'portWest',\n   'lowerNorth','secretDoorWest','secretDoorEast','pitWest']:['gateIn'",
                "'portWest',\n   'lowerNorth','secretDoorWest','secretDoorEast','pitWest'];\n const east=['gateIn'",
            ),
            (
                " function looseMap(r){",
                """ let corridor=west;
 function canReturn(r){
   return corridor===west&&r.id==='rogue'&&r.delegate&&!r.hasDirections&&
          ['no door seen','no search here','watched passage','risk at the bars'].includes(r.unproductive);
 }
 function looseMap(r){""",
            ),
            (
                "else navigate(r,route(r,'gateOut'),budget);}",
                "else if(canReturn(r)&&logicalNode(r.node)==='gateIn')navigate(r,route(r,'gateIn'),budget);else navigate(r,route(r,'gateOut'),budget);}",
            ),
            (
                "  if(orders[r.id].goal==='return'){if(!r.delegate",
                """  if(orders[r.id].goal==='return'&&r.node==='gateIn'&&canReturn(r)){
    list.push({kind:'other-side',label:'回到门厅，改走还未探查的另一侧'});return list;
  }
  if(orders[r.id].goal==='return'){if(!r.delegate""",
            ),
            (
                "  if(choice.kind==='prepare-infiltration'){",
                """  if(choice.kind==='other-side'){
    need(r.node==='gateIn'&&canReturn(r)&&distance(r.xy,geometry.points.gateIn)<EPS,'unpaid return');
    own(r,'change course','project:3A-review-from-foyer',()=>{
      const reason=r.unproductive;
      delete r.unproductive;
      corridor=east;
      orders[r.id].goal='explore';
      return {reason,atGate:[...r.xy],hidden:r.hidden,health:r.actor.hp};
    });return true;
  }
  if(choice.kind==='prepare-infiltration'){""",
            ),
            (
                "   if(passage!=='east'&&r.node==='service'){",
                """   if(corridor===west&&r.node==='service'&&r.id==='rogue'&&target!=='camp'&&
       !r.examinedService&&['workers','alarm'].includes(pivot)){
     r.examinedService=true;
     own(r,'listen at service','project:3A-local-kitchen',()=>{
       if(pivot==='workers'){
         // Audible work behind the door. Only the scout hears noise.
         abandon(r,'watched passage');
       }else{
         r.hidden=null;
         missing('3A: A giant servant actually spotted the scout and ran calling for help; positions of responders unresolved');
         r.workerCalled=true;
       }
       return {atDoor:[...r.xy],warning:pivot==='alarm',earlierDetection:pivot==='workers'};
     });return true;
   }
   if(r.workerCalled)return true;
   if(passage!=='east'&&r.node==='service'){""",
            ),
            (
                "  if(choice.kind==='examine-landing'){",
                """  if(choice.kind==='examine-landing'&&r.node==='spyhole'&&pivot==='risk'&&!r.inspectedSlot){
    r.inspectedSlot=true;
    own(r,'observe spyhole','project:3A-side-room',()=>{
      abandon(r,'risk at the bars');
      return {atWindow:[...r.xy],saw:'bars and bait',touch:false};
    });return true;
  }
  if(choice.kind==='examine-landing'){""",
            ),
        ],
    )
    return seal(root / "units", files)


def driver(root):
    text = pantry_trial.driver(root).read_text()
    x = "'workroom','check stonework'"
    require(text.count(x) == 1, "missing witness")
    return text.replace(
        x,
        "'workroom','change course','listen at service','observe spyhole','inspect wall hanging','check stonework'",
    )


def replay(out, n):
    require(
        1 <= n <= 16
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external only",
    )
    out.mkdir()
    variant = build(out)
    run = out / "reconsider.mjs"
    run.write_text(driver(out))
    print(variant.name, flush=True)
    jobs = []
    for record in pantry_trial.road_probe.subjects("probe"):
        for arm, base in OPTIONS.items():
            key = (
                arm
                + "-"
                + str(record["q"]["seed"])
                + "-"
                + record["q"]["scenario"]["variant"]
            )
            jobs.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(run),
                        str(variant),
                        json.dumps(record),
                    ],
                    env={
                        "D33_APPROACH": base,
                        "D33_RECONSIDER": arm,
                        "D33_LATCH": "ordinary",
                        "UV_THREADPOOL_SIZE": "1",
                        "CONTACT_CONTROL": "continue",
                    },
                    timeout=600,
                )
            )
    errors = []
    for x in run_jobs(jobs, n):
        if x.error or x.exitcode or x.timed_out or x.stdout_truncated:
            errors.append([x.key, x.stderr.decode()[-665:]])
        else:
            (out / (x.key + ".json")).write_bytes(
                encode(json.loads(gzip.decompress(x.stdout)))
            )
    require(not errors and len(jobs) == 96, str(errors[:1]))


if __name__ == "__main__":
    replay(Path(sys.argv[1]), int(sys.argv[2]))
