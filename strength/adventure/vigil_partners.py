"""Test who can pay for the way back. Both parties read the same external
course after B6. This experiment never grants the survey on an ordinary day."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import perch_common as chart
from . import vigil_edition as edition
from . import vigil_trials as main
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EDIT = ("treasury_finish.mjs", "storm_cove.mjs", "vigil_relay.mjs")


def build(source, out, prior, course, native):
    parent = edition.build(source, out, prior, native)
    files = {k: (parent / k).read_bytes() for k in verify_bundle(parent, parent.name)}
    verified = verify_bundle(source / course, course)
    for k in EDIT[:2]:
        data = (source / course / k).read_bytes()
        require(sha(data) == verified[k], "wrong navigation control")
        files[k] = data
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "  const available = (id) =>",
                """  const single=h.situation.teamPlan==='alone';
  const available = (id) =>""",
            ),
            (
                "&& available(id) && enough(id)",
                "&& available(id) && (id===W||enough(id))",
            ),
            ("willing: [...party],", "willing:single?[B]:[...party],"),
            (
                "carriers: [...party],",
                "carriers:party.filter(id=>(!single||id===B)&&enough(id)),",
            ),
            (
                "const solo = !inward && v.actor.dead;",
                "const solo=single||(!inward&&v.actor.dead);",
            ),
            (
                "const points = inside ? places[to] :",
                "const points = inside ? places[to].slice(0,list.length) :",
            ),
            (
                "      if (back || collision) return null;",
                """      if (back || collision) return null;
      if(id===W&&!actor(id).prepared.has(spell)&&departed){
        const right=find(v,'perch-rise');
        if(right)return right;
        const liftNow=find(v,lift.id);
        if(liftNow)return liftNow;
        const help=find(v,'vigil-companion');
        if(help)return help;
        return instruct(id,v);
      }""",
            ),
            (
                "  function visit(s, round) {",
                """  // A companion without teleportation can still attempt to
  // stabilize the carrier. It cannot make the carrier conscious for free.
  const help=action('vigil-companion',reference,o=>o.actorId===W&&local===W&&
     !actor(W).prepared.has(spell)&&channelFree(W,'main')&&at(W)===at(B)&&at(W)!==home&&
     pending(B)&&b().distance(unit(W),unit(B))<=5&&b().eyes(unit(W),unit(B))?[{}]:[],
     ()=>({ok:true,apply:true,payload:{die:random('companion',20)}}), (ctx,r)=>{
       const mod=actor(W).p.mod.Medicine,die=r.payload.die;
       assert.ok(Number.isInteger(mod));
       if(die+mod>=10){actor(B).stable=true;actor(B).failures=actor(B).successes=0;}
       events.push({op:'companion-aid',at:clock(),id:ctx.actionId,die,mod});
     });
  function visit(s, round) {""",
            ),
            (
                "adapters: [defender.claim, consent, jump, lift, aid]",
                "adapters: [defender.claim, consent, jump, lift, aid,help]",
            ),
        ],
    )
    return parent.name, seal(out, files)


def schedule():
    earlier = json.loads((main.ORIGIN / "inputs.json").read_bytes())["index"][
        "headers"
    ]["directions"]
    starts = {m: v for m, uid, v in main.groups()}
    for (m, ref, _, native, baseline), (g, side, _, _, parent, _, course, _) in zip(
        chart.batches(), earlier, strict=True
    ):
        require(m == g and ref == side, "role")
        available = {q["world"]["seed"]: v for k, q, v in baseline if k == "back"}
        jobs = []
        for arm, q, r in starts[m]:
            seed = r["prior"]["seed"]
            origin = available[seed]
            trial = next(
                ask
                for k, ask, _ in baseline
                if k == "back" and ask["world"]["seed"] == seed
            )
            for who in ("pair", "alone"):
                c = deepcopy(trial)
                c["world"]["b13Cover"] = q["world"]["b13Cover"]
                c["world"]["situation"] = dict(
                    q["world"]["situation"],
                    teamPlan=who,
                    packet=[-215, -380, 0],
                    vigil="secure",
                )
                c["policy"].update(
                    inspect=q["policy"]["inspect"], retrieval=q["policy"]["retrieval"]
                )
                jobs.append((arm, who, c, origin))
        yield m, ref, parent, course, native, jobs


def plan(groups):
    return {
        "rankEligible": False,
        "condition": "paired room only",
        "code": sha((HERE / "vigil_partners.py").read_bytes()),
        "groups": [
            [m, r, p, c, digest([[k, t, j] for k, t, j, o in cases])]
            for m, r, p, c, _, cases in groups
        ],
    }


def run(source, out, workers, probe):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(source)
        and not (out / "complete.json").exists(),
        "new output",
    )
    out.mkdir(exist_ok=True, parents=True)
    groups = list(schedule())
    spec = plan(groups)
    if probe:
        spec["probe"] = True
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(spec))
    require((out / "plan.json").read_bytes() == encode(spec), "modified choices")
    heads = []
    for m, ref, parent, course, native, jobs in groups:
        uid, engine = build(source, out, parent, course, native)
        if probe:
            jobs = jobs[:12]
        pins = []
        for i in range(0, len(jobs), 60):
            tasks = jobs[i : i + 60]
            qs = [q for k, t, q, r in tasks]
            f = out / f"{engine.name}-{i}.json"
            if not f.exists():
                rows = main.parent.transport.jobs(engine, qs, workers)
                write(f, encode([digest(qs), digest(rows), rows]))
            x, y, rows = json.loads(f.read_bytes())
            require(
                x == digest(qs) and y == digest(rows) and len(rows) == len(qs),
                "different records",
            )
            for (k, t, q, origin), r in zip(tasks, rows, strict=True):
                seen = r["first"]["prior"]
                profile = main.parent.reproduce(origin, seen["initial"]["prior"])
                require(
                    all(seen[key] == v for key, v in profile.items() if key != "next"),
                    "changed B6",
                )
            pins.append([x, y])
            print(m, ref, i + len(qs), len(jobs), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, ref, parent, course, uid, engine.name, pins])
    write(out / "complete.json", encode([digest(spec), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--probe", action="store_true")
    a = p.parse_args()
    run(a.src.resolve(), a.out.resolve(), a.workers, a.probe)
