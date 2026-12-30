"""A conditional replay of the Triboar attack. Keep the sealed 2A parents intact."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import long_road_trials as road
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent
FILE = "adventure/giants_turns.mjs"
PLANS = ("chase/same/stop", "chase/same", "guard/same", "route/same")


def edition(base, root):
    files = opened(base)
    files["adventure/raid_orders.mjs"] = (HERE / "raiders_orders.mjs").read_bytes()
    files[FILE] = (
        b"import {identify,mayPursue,mayStrikeInPassing} from './raid_orders.mjs';\n"
        + files[FILE]
    )
    change(
        files,
        FILE,
        [
            (
                " function npcTarget(r){",
                (HERE / "raiders_orders.js.inc").read_text()
                + "\n function npcTarget(r){",
            ),
            (
                "  if(r.kind==='Orc'){\n   const archers=",
                """  if(isEnemy(r)&&!chasing){
    candidates=candidates.filter(t=>mayPursue({objective:r.retreatReceived?'cover':r.job,observed:identify(t)}));
  }
  if(r.kind==='Orc'){
   const archers=""",
            ),
            (
                "  return candidates.sort((a,b)=>range(r,a)-range(r,b)",
                "  const pick=candidates.sort((a,b)=>range(r,a)-range(r,b)",
            ),
            (
                " }\n function withdrawOrder(r){",
                """  if(isEnemy(r))seenDecision('aim',r,{target:pick?.id??null,to:pick?.xy.slice()??null,
      covering:!!r.retreatReceived,riding:r.mount??null});
  return pick;
 }
 function withdrawOrder(r){""",
            ),
            (
                "  const target=npcTarget(r);if(!target)return true;",
                """  const target=npcTarget(r);
  incidental(r,target,0);
  if(!target)return true;""",
            ),
            (
                "   if(isGiant(r))markOrigin(r,previous,q.p);",
                """   if(isGiant(r))markOrigin(r,previous,q.p);
   incidental(r,goal,index+1);""",
            ),
            (
                "  if((range(r,target)<=w.melee.reach",
                """  if(!chasing&&(frame.paid||frame.movementUnresolved||!able(r.actor)||r.departed))return true;
  if((range(r,target)<=w.melee.reach""",
            ),
            (
                "return Object.freeze({area:",
                "return Object.freeze({raid:()=>choices,area:",
            ),
        ],
    )
    (root / "programs").mkdir(exist_ok=True, parents=True)
    return seal(root / "programs", files)


def driver():
    src = road.observer().replace(
        "  process.env.STREET_AREA=plan;",
        """  const [policy,arts,limit='continue']=plan.split('/');
  process.env.RAID_POLICY=policy;
  process.env.STREET_AREA=arts;
  process.env.RAID_FOLLOW=limit;""",
    )
    src = src.replace(
        "  while(follow&&",
        """  const extended=!follow&&!early.state.done&&!early.coverage.material.length&&h.player.inCombat();
  while((follow||extended&&process.env.RAID_FOLLOW!=='stop')&&""",
    )
    return src.replace(
        "    exitLog:log.filter",
        """    extended, decisions:h.referee.registry.raid(),
    field:npcs.map(x=>[x.id,x.hp,x.dead,x.departed,x.point??x.lastLocalPoint,x.mountedOn,x.burning,x.stable]),
    notices:log.flatMap((e,i)=>e.action==='retreat-order-received'||e.action==='giant-withdrawal-order'||
      e.action==='fire-target-received'||e.action==='raider-left'||e.action==='fragment-carried-away'||
      e.action==='giant-retreat-intent'||e.action==='building-ignited'||e.action==='mount-loss-blocked'||
      e.action==='forced-overlap'||e.action==='dismount'||e.action==='mount-loss' ? [{...e,seq:i}]:[]),
    attacks:log.flatMap((e,i)=>e.target&&e.faces&&Number.isFinite(e.modifier)?
      [[i,e.round,e.turn,e.at,e.id,e.action,e.target,e.range,e.hit,e.reduced]]:[]),
    travel:log.flatMap((e,i)=>e.action==='movement-budget'&&e.path.length?[[i,e.round,e.turn,e.id,e.from,e.to,e.cost]]:[]),
    ledger:log.flatMap((e,i)=>e.action==='damage'&&(e.id.startsWith('civil-')||e.id==='buster')?
      [[i,e.round,e.turn,e.at,e.id,e.cause,e.amount,e.after.hp,e.after.dead]]:[]),
    exitLog:log.filter""",
    )


def cases(source, base, root):
    require(
        all(
            not f.resolve().is_relative_to(ROOT.resolve()) for f in [source, base, root]
        ),
        "external only",
    )
    root.mkdir(parents=True, exist_ok=True)
    runner = root / "raid.mjs"
    if not runner.exists():
        runner.write_text(driver())
    require(runner.read_text() == driver(), "changed driver")
    known = {}
    for q, folder, old, prev in road.cases(source, base / "streets", base / "south"):
        if folder not in known:
            known[folder] = edition(folder, root)
        dest = known[folder]
        yield q, dest, prev, root / "results" / dest.name / prev.name


def run(source, base, root, n, only=0, policies=PLANS, generate=cases):
    require(1 <= n <= 16, "worker count")
    jobs = []
    for q, folder, prior, path in generate(source, base, root):
        if only and (q["seed"] % 100) > only:
            continue
        if path.exists():
            packet = json.loads(gzip.decompress(path.read_bytes()))
            require(
                packet["input"] == q
                and list(packet["choices"]) == list(policies)
                and packet["rankEligible"] is False,
                "stale raid",
            )
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        args = {"input": q, "where": str(path), "policies": policies}
        jobs.append(
            Job(
                digest(q),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(root / "raid.mjs"),
                    str(folder),
                    "2A",
                    json.dumps([args]),
                ],
                timeout=520,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    for i in range(0, len(jobs), 48):
        errors = []
        for t in run_jobs(jobs[i : i + 48], n):
            if t.error or t.timed_out or t.exitcode or t.stdout_truncated:
                errors.append([t.key, t.stderr.decode(errors="replace")[:1480]])
        require(not errors, str(errors[:1]))
        print(min(i + 48, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    run(
        *map(Path, sys.argv[1:4]),
        int(sys.argv[4]),
        int(sys.argv[5]) if len(sys.argv) > 5 else 0,
    )
