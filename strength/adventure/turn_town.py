"""Independent rescue windows in the repaired 2A town. Preserve both scales and both seats."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import slot_higher as high
from . import slot_trials as trials
from . import turn_capture as capture
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest

MODES = ("regular", "both")


def apply(files):
    capture.clock(files, cave=True)
    files["adventure/turn_tape.mjs"] += (
        b"\n" + (capture.HERE / "turn_delay.js.inc").read_bytes()
    )
    p = "adventure/giants_turns.mjs"
    a = "adventure/aftermath_aid.mjs"
    files[p] = (
        b"import {enter as traceEntry,waitOne} from './turn_tape.mjs';\n" + files[p]
    )
    files[a] = b"import {waitOne} from './turn_tape.mjs';\n" + files[a]
    install(
        files,
        p,
        [
            (
                "   need(!started&&id==='triboar'",
                "   traceEntry(day,'street');\n   need(!started&&id==='triboar'",
            ),
            (
                "near(pc,t,60)){const rank=cast(i,'Healing Word');",
                """near(pc,t,60)){
    const pass=process.env.HOLD_ONE==='yes'&&spellReady(i,'Healing Word')&&waitOne(day,ids.indexOf(t.id),'street');
    const rank=pass?null:cast(i,'Healing Word');""",
            ),
        ],
    )
    install(
        files,
        a,
        [
            (
                "    if (word && distance <= 60 && current.includes('Healing Word')) {",
                """    if (word && distance <= 60 && current.includes('Healing Word') &&
         !(process.env.HOLD_ONE==='yes'&&waitOne(day,ids.indexOf(t.id),'street'))) {""",
            )
        ],
    )


def make(work, root):
    dest = root / "town"
    dest.mkdir(exist_ok=True, parents=True)
    paths = {}
    for k, h in high.build(work).items():
        files = opened(work / "higher" / h)
        apply(files)
        paths[k] = seal(dest, files).name
    return paths


def script():
    main = trials.driver().decode().split("// One immutable case")[0]
    main = main.replace(
        "    budget:h.referee.registry.costs(),",
        "    turnLedger:diary.observe(h.day),deferred:diary.exception(h.day)??null,budget:h.referee.registry.costs(),",
    )
    require("turnLedger:" in main, "observer changed")
    return (
        main
        + """
const diary=await load('adventure/turn_tape');
process.env.ADVENTURE_RESERVE='spend';
for(const {where,...input}of JSON.parse(raw)){
 const observations={};
 for(const label of ['regular','both']){
  const key=label;
  process.env.STREET_ORDER=label;
  process.env.HOLD_ONE='no';
  const current=await town(input);
  let later=null;
  if(current.events.some(t=>t.action==='Healing Word'&&['rogue','warlock','wizard'].includes(t.target)&&t.before.hp===0)){
    process.env.HOLD_ONE='yes';later=await town(input);
    if(!later.deferred){assert.equal(later.tape,current.tape);later=null;}
  }
  observations[key]={current,later};
 }
 writeFileSync(where,gzipSync(JSON.stringify({input,observations,edition:folder.split('/').at(-1),rankEligible:false})),{flag:'wx'});
}
"""
    )


def run(base, root, n, pilot=False):
    require(
        not root.resolve().is_relative_to(trials.ROOT.resolve()) and 1 <= n <= 16,
        "external physical workers",
    )
    codes = make(base, root)
    where = root / "town"
    js = where / "capture.mjs"
    if not js.exists():
        js.write_text(script())
    require(js.read_text() == script(), "town changed")

    def collect(q):
        dest = where / (digest(q) + ".gz")
        code = codes[trials.actor(q)]
        if dest.exists():
            require(trials.readout(where, q)["edition"] == code, "stale case")
            return
        path = Path(str(dest) + ".raw")
        cmd = [
            "node",
            "--v8-pool-size=1",
            str(js),
            str(where / code),
            "2A",
            json.dumps([dict(q, where=str(path))]),
        ]
        t = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            timeout=600,
            env=os.environ
            | {
                "DRAW_RULE": "separate",
                "DRAW_CHECK": "clean",
                "UV_THREADPOOL_SIZE": "1",
            },
        )
        if t.returncode:
            raise ValueError((q, t.stderr.decode()[:1100]))
        path.rename(dest)

    with ThreadPoolExecutor(max_workers=n) as pool:
        jobs = [pool.submit(collect, q) for q in trials.queries("2A", pilot)]
        for i, job in enumerate(jobs, 1):
            try:
                job.result()
            except Exception:
                for task in jobs:
                    task.cancel()
                raise
            if i % 16 == 0:
                print("town", i, flush=True)
    print("town complete", len(jobs), flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), "pilot" in sys.argv)
