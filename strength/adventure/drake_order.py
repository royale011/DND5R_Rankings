"""Use one initiative roll per arriving group. Replay B6 through recovery or loss."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import captive_initiative, turn_cave
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import sha
from .validation import digest, encode

TURN = "adventure/fungi_turns.mjs"
COMBAT = "runtime/standard/tier-adventure-days/trial/combat.mjs"


def patch(base, root):
    files = opened(base)
    files["adventure/b6-order.json"] = encode(captive_initiative.authority())
    change(
        files,
        COMBAT,
        [
            (
                "if(o.sceneInitiative&&e.dormant)continue;if(first){",
                """if(o.sceneInitiative&&e.dormant)continue;
      if(first&&o.sceneInitiative&&o.groupRoll)e.order=o.groupRoll(i,dice,'entry');
      else if(first){""",
            ),
            (
                "        e.order=dice.die(20)+(e.m.init??0);",
                "        e.order=o.groupRoll?o.groupRoll(i,dice,'hatch'):dice.die(20)+(e.m.init??0);",
            ),
        ],
    )
    change(
        files,
        TURN,
        [
            (
                "  function resumeOrder(initiatives){",
                """  const ordersSeen=[],leaders=new Map();
  function groupRoll(i,dice,phase){
    const r=rows[i],unit=phase+'/'+r.name;
    need(!reroll&&!r.e.dormant&&!r.e.m.initEdge,'unbound initiative grouping');
    if(!leaders.has(unit))leaders.set(unit,{who:r.id,face:dice.die(20)});
    else dice.uniform(); // Keep other actors' preassigned draws unchanged.
    const {who,face}=leaders.get(unit);
    ordersSeen.push([phase,r.id,who,face,r.e.m.init,frame.boundary.round,frame.boundary.index??'-']);
    return face+r.e.m.init;
  }
  function resumeOrder(initiatives){""",
            ),
            (
                "dispatch:{sceneInitiative:true,resumeOrder,",
                "dispatch:{sceneInitiative:true,groupRoll,resumeOrder,",
            ),
            (
                "choicesMade:()=>structuredClone(eventsByEnemy)",
                "orders:()=>structuredClone(ordersSeen),choicesMade:()=>structuredClone(eventsByEnemy)",
            ),
        ],
    )
    inner = "runtime/standard/function-engine.json"
    stamps = json.loads(files[inner])
    for k in stamps:
        if "runtime/standard/" + k in files:
            stamps[k] = sha(files["runtime/standard/" + k])
    files[inner] = encode(stamps)
    return seal(root, files)


def observer():
    return turn_cave.script().replace(
        "  result.selection=",
        "  result.drakeOrder=t.referee.registry.orders();\n  result.selection=",
    )


def editions(source, root):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (source, root)),
        "outside checkout",
    )
    require(
        (source / "observe.mjs").read_text() == turn_cave.script(),
        "previous B6 binding",
    )
    root.mkdir(exist_ok=True, parents=True)
    runner = root / "observe.mjs"
    if not runner.exists():
        runner.write_text(observer())
    require(runner.read_text() == observer(), "different B6 driver")
    versions = {}
    for q in turn_cave.jobs():
        if q["key"] in versions:
            continue
        version = turn_cave.old.readout(source, q)["edition"]
        versions[q["key"]] = (version, patch(source / version, root))
    return versions


def run(source, root, n, limit):
    require(1 <= n <= 16, "physical processors only")
    versions = editions(source, root)
    jobs = []
    for key, (_, code) in versions.items():
        want = []
        for q in turn_cave.jobs():
            if q["key"] != key:
                continue
            dest = root / (digest(q) + ".gz")
            if dest.exists():
                require(
                    turn_cave.old.readout(root, q)["edition"] == code.name,
                    "wrong cache",
                )
            else:
                want.append(dict(q, where=str(dest)))
        if limit:
            want = want[:limit]
        for i in range(0, len(want), 8):
            batch = want[i : i + 8]
            jobs.append(
                Job(
                    digest(batch),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(root / "observe.mjs"),
                        str(code),
                        "1B",
                        json.dumps(batch),
                    ],
                    timeout=160,
                    env={
                        "UV_THREADPOOL_SIZE": "1",
                        "DRAW_RULE": "separate",
                        "DRAW_CHECK": "clean",
                    },
                )
            )
    for i in range(0, len(jobs), 20):
        for t in run_jobs(jobs[i : i + 20], n):
            require(
                not t.exitcode
                and not t.error
                and not t.timed_out
                and not t.stdout_truncated,
                t.stderr.decode(errors="replace")[:1400],
            )
        print(min(i + 20, len(jobs)), len(jobs), flush=True)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        int(sys.argv[4]) if len(sys.argv) > 4 else 0,
    )
