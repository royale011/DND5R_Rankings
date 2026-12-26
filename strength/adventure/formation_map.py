"""External scouting sensitivity only. No advance warning of which enemy will use which road."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_secondary as trials
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode


def plans():
    for old in trials.extra("3A"):
        if old["window"] == "body":
            continue
        for style in ("posts", "rotate"):
            yield old | {"map": style}


def marker(root, parent):
    files = opened(parent)
    change(
        files,
        "adventure/steading.mjs",
        [
            (
                "twoMappedExits:false",
                "twoMappedExits:true,watchPoints:['junction','junction2'],enemyRouteKnown:false",
            ),
        ],
    )
    return seal(root / "units", files)


def driver():
    text = trials.driver("3A")
    return text.replace(
        "const initial=kit[start](t,q.choice);",
        """const orders=[];
function reroute(id,reason,signal){
 const v=t.player.view(id).observation.visible.local;
 if(!v.own.able||v.foes.some(z=>z.visible&&z.aliveObserved&&!z.stuporObserved))return;
 const before=v.own.point;
 t.player.order(id,{watchPoint:'junction2'});
 orders.push({id,reason,at:t.player.now(),before,known:v.knowledge.haltedForces,signal});
}
if(q.map==='posts')for(const id of ['warlock','rogue']){
 t.player.order(id,{watchPoint:'junction2'});
 orders.push({id,reason:'mapped camp plan',at:t.player.now()});
}
const initial=kit[start](t,q.choice);
if(q.map==='rotate'&&t.player.active()){
 for(const id of ['warlock','rogue']){
  const v=t.player.view(id).observation.visible.local;
  if(v.knowledge.haltedForces.includes('force1'))reroute(id,'first stopped',v.knowledge.haltedForces);
 }
}""",
    ).replace(
        "const summary={at:r.at,",
        """const summary={orders,at:r.at,
  east:t.referee.registry.history.filter(x=>x.action==='movement'&&['warlock','rogue'].includes(x.id)&&x.to?.[1]>150&&x.to?.[0]>620)
    .map(v=>[v.at,v.id,v.from,v.to,v.cost,v.budget]).slice(0,50),""",
    )


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 10,
        "external workers",
    )
    out = root / "mapped"
    out.mkdir(parents=True, exist_ok=True)
    parent = Path(trials.prepare(root, "3A")[1])
    program = marker(root, parent)
    script = out / "map.mjs"
    if not script.exists():
        script.write_text(driver())
    require(script.read_text() == driver(), "stale observer")
    tasks = []
    work = {}
    for q in plans():
        job = digest(q)
        path = out / (job + ".json")
        if path.exists():
            require(json.loads(path.read_bytes())["q"] == q, "changed plan")
            continue
        work[job] = (q, path)
        tasks.append(
            Job(
                job,
                [
                    "node",
                    "--v8-pool-size=1",
                    str(script),
                    "3A",
                    str(program),
                    json.dumps(q),
                ],
                timeout=850,
                env={"UV_THREADPOOL_SIZE": "1"},
            )
        )
    errors = []
    for i in range(0, len(tasks), n):
        for v in run_jobs(tasks[i : i + n], n):
            q, dest = work[v.key]
            if v.timed_out or v.error or v.exitcode or v.stdout_truncated:
                errors.append([q, v.stderr.decode(errors="replace")[:1200]])
                continue
            a = json.loads(v.stdout)
            require(a["q"] == q and not a["rankEligible"], "unknown")
            with dest.open("xb") as f:
                f.write(
                    encode(
                        a
                        | {
                            "program": program.name,
                            "runner": digest(script.read_text()),
                        }
                    )
                )
        print(i, len(tasks), str(errors[:1]), flush=True)
        require(not errors, "invalid map switch")


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
