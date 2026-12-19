"""From the verified approach to an actual destination. Stop at the arrival,
not a claimed hoard, battle result, or the outcome of another later attempt."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import treasury_basin as lower
from . import treasury_trail as mile
from . import treasury_transport as io
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

FILES = ("treasury_track.mjs", "treasury_finish.mjs")
CHANGES = (
    "storm.mjs",
    "storm_cove.mjs",
    "cove_eye.mjs",
    "cove_west_run.mjs",
    "storm_cove_policy.mjs",
)


def add(files):
    files.update({n: (HERE / n).read_bytes() for n in FILES})
    install(
        files,
        "storm.mjs",
        [
            (
                "extension?.map(coords,paths);",
                """extension?.map(coords,paths);
  Object.assign(coords,{'trail-30':[405,470,0],'trail-60':[435,470,0],'trail-65':[440,470,0]});
  paths.push(['cove','trail-30',30],['trail-30','trail-60',30],['trail-60','trail-65',5]);""",
            ),
            (
                "day=extension?.bind({reachInput:",
                "day=extension?.bind({westTrack:()=>west.report(),far:situation.remoteCast,reachInput:",
            ),
        ],
    )
    install(
        files,
        "storm_cove.mjs",
        [
            (
                "paths.push(...passages);westMap(coords,paths);",
                """paths.push(...passages);westMap(coords,paths);
  // Reconnect just the physical lair. Never reenable the superseded approach.
  const zones={},legs=[];layout(zones,legs);
  for (const [name,point] of Object.entries(zones)) if(name.startsWith('B13-'))coords[name]=point;
  paths.push(...legs.filter(leg=>leg.slice(0,2).every(name=>name.startsWith('B13-'))));""",
            ),
            (
                "const feet=rule.span(offset);",
                """const feet=rule.span(offset);
        const origin=h.reachInput.coords[from],destination=h.reachInput.coords[to];
        check(origin.every((x,j)=>x+offset[j]===destination[j]),'claimed target and Session coordinates disagree');""",
            ),
            (
                "sourceRef:ref(DD),offset,feet,ids,from,to,outcome",
                "sourceRef:ref(DD),offset,feet,ids,from,to,origin,destination,outcome",
            ),
            ("isOpen:()=>passageOpen", "isOpen:()=>h.westTrack().west"),
            (
                "import {westMap}",
                "import {way,anchor} from './treasury_track.mjs';\nimport {westMap}",
            ),
            (
                "const doorZone=z=>z==='cove'||z==='B13-entry';",
                "const doorZone=z=>way.includes(z)||z==='B13-entry';",
            ),
            (
                "const to=here==='cove'?itinerary.to:itinerary.from;",
                "const to=here===itinerary.from?itinerary.to:itinerary.from;",
            ),
            (
                """const routeFor=id=>briefings.get(id)?.itinerary??vision.itinerary(id)??
      relay.resolve(id,'cove','B13-entry',offset,rules[DD].row.range.distance.amount);""",
                """const routeFor=id=>{
      const limit=rules[DD].row.range.distance.amount;
      const r=briefings.get(id)?.itinerary??vision.itinerary(id)??relay.resolve(id,'cove','B13-entry',offset,limit);
      const i=way.indexOf(at(id));
      if(!r||i<1)return r;
      if(r.basis!=='reported-course')return null;
      const step=anchor(r.offset,way[i]);
      if(step.feet>limit)return null;
      return {...r,from:step.place,offset:step.vector,returnOffset:step.vector.map(x=>-x||0)};
    };""",
            ),
        ],
    )
    install(
        files,
        "cove_eye.mjs",
        [
            (
                "import {actualStep,segments,threshold,offset,inverse,seen} from './horizon_map.mjs';",
                "import {offset,inverse} from './horizon_map.mjs';\nimport {track,pathEvidence,look}from './treasury_track.mjs';",
            ),
            (
                "  // Actual route to the first padlock. Subsequent branch selection\n  // is a declared exploration condition, never supplied in the report.\n  const path=['cove',...segments.slice(0,threshold).map(x=>x.to)];",
                "  const segments=track(h.far);const start=h.far?'trail-65':'cove';",
            ),
            (
                """  const visited=[];
  function visit(id,zone){
    if(id===scout&&at(id)===zone&&path[visited.length]===zone&&visited.length<path.length){
      visited.push(zone);
    }
  }""",
                "  function visit(){}",
            ),
            (
                "!direction&&visited.length===path.length&&together()",
                "!direction&&together()&&!!pathEvidence(h.westTrack())",
            ),
            (
                "'describe-return-route',sources.B5.ref",
                "'describe-return-route','DrDe-BtS:2d3'",
            ),
            (
                "through:'B5-lock',walked:[...visited]",
                "through:'west-opening',walked:pathEvidence(h.westTrack())",
            ),
            ("||sensor||at(actor)!=='cove'", "||sensor||at(actor)!==start"),
            (
                "ctx.paid&&direction&&at(actor)==='cove'",
                "ctx.paid&&direction&&at(actor)===start",
            ),
            ("information:[{place:'cove',range:0", "information:[{place:start,range:0"),
            (
                "course=logCourse({actor,origin:at(actor)",
                "course=logCourse({actor,origin:'cove'",
            ),
            (
                "const obstructed=(step.from==='B5-lock'&&!isOpen())||(step.to==='B9'&&corridor==='blocked');",
                """const obstructed=step.cells.some(p=>p[0]===240&&p[1]===245)&&(!isOpen()||corridor==='blocked');""",
            ),
            (
                "      course.advance({who:ctx.actorId",
                "      if(!rec.approach)course.advance({who:ctx.actorId",
            ),
            ("?actualStep(step.from,step.to):null", "?step.vector:null"),
            (
                "rec.observers=seen(step,corridor);",
                "rec.observers=look(step,corridor);",
            ),
        ],
    )
    # Direction choices are delegated to the bound scene. No stale
    # controller referencing the old route is exported by this edition.
    files["cove_eye.mjs"] = files["cove_eye.mjs"].split(b"// No corridor variant")[0]
    install(
        files,
        "storm_cove_policy.mjs",
        [("import {scoutByEye} from './cove_eye.mjs';", "")],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "import {travelReceipt}from './cove_haze.mjs';",
                "import {afterFirst} from './treasury_finish.mjs';",
            ),
            (
                "  console.log(JSON.stringify({seed:world.seed,label,...result,road:travelReceipt(s,result)}));",
                """  console.log(JSON.stringify({seed:world.seed,label,...structuredClone(result),next:afterFirst(s,result,world,policy)}));""",
            ),
        ],
    )


def build(source, path, uid, native):
    prev = lower.build(source, path, uid, native)
    files = {k: (prev / k).read_bytes() for k in verify_bundle(prev, prev.name)}
    mile.split(files)
    add(files)
    return lower.edition.seal(path, files)


def query(q, option):
    j = deepcopy(q)
    j["policy"].update(far=option != "near", skip=7 if option == "missing" else -1)
    w = j["world"]
    w["situation"]["remoteCast"] = j["policy"]["far"]
    w["corridor"] = {"closed": "blocked", "unknown": "investigate"}.get(
        option, "exposed"
    )
    return j


def batches(probe):
    for m, ref, uid, native, qs in mile.schedule(False):
        jobs = []
        for q in qs:
            if q["policy"]["gift"]:
                continue
            if probe and q["world"]["seed"] != 195733001:
                continue
            for opt in (
                ("far",) if ref else ("far", "near", "unknown", "closed", "missing")
            ):
                jobs.append(query(q, opt))
        yield m, ref, uid, native, jobs


def plan(probe):
    return {
        "rankEligible": False,
        "probe": probe,
        "base": digest(mile.plan(False)),
        "code": {
            k: sha((HERE / k).read_bytes()) for k in (*FILES, "treasury_survey.py")
        },
        "cases": [[m, r, digest(jobs)] for m, r, _, _, jobs in batches(probe)],
    }


def run(source, work, probe, workers):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "complete.json").exists(),
        "new destination",
    )
    work.mkdir(exist_ok=True, parents=True)
    protocol = plan(probe)
    if not (work / "plan.json").exists():
        write(work / "plan.json", encode(protocol))
    require((work / "plan.json").read_bytes() == encode(protocol), "changed course")
    headers = []
    for m, ref, uid, native, jobs in batches(probe):
        engine = build(source, work, uid, native)
        pins = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            p = work / f"{engine.name}-{i}.json"
            if not p.exists():
                rows = io.jobs(engine, batch, workers)
                write(p, encode([digest(batch), digest(rows), rows]))
            a, b, rows = json.loads(p.read_bytes())
            require(
                a == digest(batch) and b == digest(rows) and len(batch) == len(rows),
                "changed observer",
            )
            pins.append([a, b])
            print(m, ref, i + len(rows), flush=True)
        verify_bundle(engine, engine.name)
        headers.append([m, ref, engine.name, pins])
    write(work / "complete.json", encode([digest(protocol), headers]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.probe, a.workers)
