"""Bounded sensitivity for the three specific 2A late openings and all their counterparts."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import draw_trials as trial
from . import street_return as party
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

MASS = (100, 150, 250)
CASES = (31912101, 31912102, 31912106)


def requests():
    for q in trial.inputs("2A"):
        if q["seed"] in CASES:
            for n in MASS:
                yield {**q, "load": n}


def augment(path, n):
    require(n in MASS, "undeclared weight")
    body = edition.files(path)
    file = "adventure/aftermath_aid.mjs"
    install(
        body,
        file,
        [
            (
                "  const bodyMass =",
                f"""  const residentLoad = {n};
  const residents = new Set();
  const bodyMass =""",
            ),
            (
                " + bodyMass[t.pc];",
                " + (t.job==='civilian'?residentLoad:bodyMass[t.pc]);",
            ),
            (
                "body: bodyMass[t.pc]",
                "body: t.job==='civilian'?residentLoad:bodyMass[t.pc]",
            ),
            (
                "    if (reached && setOut.has(r.id)) return false;",
                """    if(reached && residents.has(r.id)) return false;""",
            ),
            (
                "    if(reached){\n      if(!clear)return false;",
                """    if(reached || responding.get(r.id)?.startsWith('civil-')){
      if(!clear){responding.delete(r.id);return false;}
      // One additional return after the original party. Highest priority is
      // still a visible teammate. No access to the referee's stability flags.
      if(!reached||setOut.has(r.id)||!choices.length){
        if(reached && choices.length)return false;
        const targets=v.allies.filter(t=>t.id.startsWith('civil-')&&t.visible&&t.down&&!t.dead&&t.point[1]>-245&&!heldBy(t.id));
        targets.sort((x,y)=>x.distance-y.distance||x.id.localeCompare(y.id));
        choices.push(...targets);
      }
    }
    if(reached){
      if(!clear)return false;""",
            ),
            (
                "setOut.add(r.id);responding.set(r.id,found.id);",
                """if(found.id.startsWith('civil-'))residents.add(r.id);
      else setOut.add(r.id);
      responding.set(r.id,found.id);""",
            ),
            (
                "    patientOf.delete(r.id);",
                """    patientOf.delete(r.id);
    if(reason==='safety' && t.job==='civilian' && t.arrived===undefined){
      t.arrived=frame().now;
      note({action:'carried-resident',id:t.id,carrier:r.id,point:[...t.xy],alive:!t.actor.dead});
    }""",
            ),
        ],
    )
    return edition.seal(path.parent, body)


def observer():
    return party.observer().replace(
        b"'visible-return',", b"'visible-return', 'carried-resident',"
    )


def label():
    return {
        "rankEligible": False,
        "mass": list(MASS),
        "selected": list(CASES),
        "requests": digest(list(requests())),
        "observer": sha(observer()),
        "parent": party.header(),
    }


def run(work, workers):
    require(not work.is_relative_to(ROOT), "external experiment required")
    out = work / "residents"
    out.mkdir(exist_ok=True)
    trial.keep(out / "plan.json", encode(label()))
    trial.keep(out / "watch.mjs", observer())
    parents = json.loads((work / "return/versions.json").read_bytes())
    pool = {
        (*k, n): augment(work / "bases/giants" / v, n)
        for *k, v in parents
        for n in MASS
    }
    trial.keep(out / "editions.json", encode([[*k, v.name] for k, v in pool.items()]))
    jobs = []
    pending = []
    for q in requests():
        version = pool[*trial.address(q), q["load"]]
        full = {**q, "arm": "residents"}
        k = digest(full)
        target = out / (k + ".json.gz")
        part = out / (k + ".part")
        pending.append((q, version, target, part))
        if target.exists() or part.exists():
            continue
        payload = [{**full, "where": str(part)}]
        jobs.append(
            Job(
                k,
                [
                    "node",
                    "--v8-pool-size=1",
                    str(out / "watch.mjs"),
                    str(version),
                    "2A",
                    json.dumps(payload),
                ],
                env={
                    "UV_THREADPOOL_SIZE": "1",
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                },
                timeout=220,
            )
        )
    if jobs:
        for r in run_jobs(jobs, workers):
            require(
                r.exitcode == 0 and not r.error and not r.timed_out,
                r.key + " " + r.stderr.decode(errors="replace")[-940:],
            )
    pins = []
    for q, v, target, part in pending:
        item = trial.old.load(target if target.exists() else part)
        pins.append(trial.read(q, "residents", item, v.name))
        if not target.exists():
            part.replace(target)
    for v in pool.values():
        verify_bundle(v, v.name)
    trial.keep(out / "complete.json", encode({"plan": digest(label()), "pins": pins}))
    print(len(pins))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.work.resolve(), args.workers)
