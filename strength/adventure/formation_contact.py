"""Costs at a genuinely unseen occupied space. The observation belongs to the referee."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import formation_map as maps
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

REASON = "Actual contact with a still-unseen creature needs a bound contact observation; no private route planning"


def alter(root, parent):
    files = opened(parent)
    name = "adventure/steading_turns.mjs"
    change(
        files,
        name,
        [
            (
                "  const start=[...r.xy],length=distance(start,to);",
                """  if(frame.pausedFor===r)return 0;
  const start=[...r.xy],length=distance(start,to);""",
            ),
            (
                "    if(c.some(b=>!b.actor.dead&&b.team!==r.team&&!visible(r,b))){missing('"
                + REASON
                + "');break;}",
                """    // The public choice has already fixed the ray. An occupied square
    // doesn't grant vision, an attack or a new destination.
    const unseen=c.filter(b=>!b.actor.dead&&b.team!==r.team&&!visible(r,b));
    if(unseen.length){
      if(!unseen.every(b=>otherSpaceCost(r,b).pass&&otherSpaceCost(r,b).extra)){
        missing('No bound hidden passage');break;
      }
      frame.unexpected=r;
    }""",
            ),
            (
                "   r.xy=q;if(r.force&&r.leftGateAt===undefined){",
                """   if(frame.unexpected===r&&c.some(b=>!b.actor.dead&&b.team!==r.team&&!visible(r,b))&&!frame.obstructed){
     frame.obstructed=true;
     note({action:'unseen-step',id:r.id,origin:prev,point:q,goal:to,budget,cost,spent,unknown:c.filter(b=>!b.actor.dead&&b.team!==r.team&&!visible(r,b)).map(b=>[b.id,r.size,b.size,otherSpaceCost(r,b).pass,illuminated(b),invisible(b)])});
     if(process.env.CONTACT_CONTROL==='pause'&&!r.pausedOnce)frame.firstEmpty=r;
   }
   r.xy=q;if(r.force&&r.leftGateAt===undefined){""",
            ),
            (
                "crossing:'actual ground reference reached the exit plane'});break;}}if(d>=max-EPS)break;",
                """crossing:'actual ground reference reached the exit plane'});break;}}
   if(frame.firstEmpty===r&&!contacts(q).some(b=>!b.actor.dead)){
      frame.pausedFor=r;r.pausedOnce=true;
      note({action:'paused-clear',id:r.id,point:q,budget,spent});
      break;
   }
   if(d>=max-EPS)break;""",
            ),
            (
                "if(contacts(r.xy).some(b=>!b.actor.dead)&&!forced&&able(r.actor)&&!continuation.length){missing('Movement ended inside another creature; further legal continuation is unbound');}",
                """if(contacts(r.xy).some(b=>!b.actor.dead)&&!forced&&able(r.actor)&&!continuation.length){
      const remaining=contacts(r.xy).filter(b=>!b.actor.dead);
      // Only an unanticipated shared endpoint with smaller unseen occupants
      // is supported here. A larger mover avoids the Prone condition.
      if(remaining.every(b=>b.team!==r.team&&!visible(r,b)&&r.width>b.width&&otherSpaceCost(r,b).pass)){
        note({action:'involuntary-overlap',id:r.id,atPoint:r.xy,count:remaining.length});
      }else missing('Movement ended inside another creature; further legal continuation is unbound');
   }""",
            ),
        ],
    )
    return seal(root / "units", files)


def script():
    return maps.driver().replace(
        "   contacts:t.referee.registry.history.filter",
        """   bumps:t.referee.registry.history.filter(e=>['unseen-step','paused-clear','involuntary-overlap'].includes(e.action)),
   contacts:t.referee.registry.history.filter""",
    )


def interrupted(root):
    folder = root / "mapped"
    for q in maps.plans():
        p = folder / (digest(q) + ".json")
        doc = json.loads(p.read_bytes())
        require(doc["q"] == q and doc["runner"] == digest(maps.driver()), "wrong plan")
        if REASON in doc["summary"]["gaps"]:
            yield q, doc


def run(root, n):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 12, "external"
    )
    out = root / "contact"
    out.mkdir(exist_ok=True)
    code = out / "resume.mjs"
    if not code.exists():
        code.write_text(script())
    require(code.read_text() == script(), "wrong observer")
    jobs = []
    active = {}
    parents = {}
    for q, doc in interrupted(root):
        v = doc["program"]
        if v not in parents:
            parents[v] = alter(root, root / "units" / v)
        for opt in ("continue", "pause"):
            key = digest([q, opt])
            dest = out / (key + ".json")
            if dest.exists():
                t = json.loads(dest.read_bytes())
                require(
                    t["q"] == q
                    and t["program"] == parents[v].name
                    and t["runner"] == digest(script())
                    and t["option"] == opt,
                    "old test",
                )
                continue
            active[key] = (q, doc, parents[v].name, opt, dest)
            jobs.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(code),
                        "3A",
                        str(parents[v]),
                        json.dumps(q),
                    ],
                    timeout=720,
                    env={"UV_THREADPOOL_SIZE": "1", "CONTACT_CONTROL": opt},
                )
            )
    print("replays", len(jobs), flush=True)
    errors = []
    for t in run_jobs(jobs, n):
        q, doc, program, opt, path = active[t.key]
        if t.error or t.exitcode or t.timed_out or t.stdout_truncated:
            errors.append([q, opt, t.stderr.decode(errors="replace")[:1254]])
            continue
        value = json.loads(t.stdout)
        require(
            value["q"] == q
            and value["prefix"] == doc["prefix"]
            and not value["rankEligible"],
            "prior changed",
        )
        with path.open("xb") as f:
            f.write(
                encode(
                    value
                    | {
                        "program": program,
                        "parent": doc["program"],
                        "runner": digest(script()),
                        "option": opt,
                    }
                )
            )
    require(not errors, str(errors[:1]))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
