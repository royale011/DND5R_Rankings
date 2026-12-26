"""A second objective. Preserve the sealed B6 rosters, emergency policy and encounter rolls."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import slot_trials as old
from . import turn_capture as capture
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest

HERE = Path(__file__).parent


def patch(files):
    capture.clock(files, cave=True)
    files["adventure/turn_tape.mjs"] += (
        b"\n" + (HERE / "turn_delay.js.inc").read_bytes()
    )
    main = "adventure/fungi_turns.mjs"
    files[main] = (
        b"import {enter as traceEntry,waitOne} from './turn_tape.mjs';\n" + files[main]
    )
    install(
        files,
        main,
        [
            (
                "  function open(id,zone,now,positions){",
                """  function open(id,zone,now,positions){
    traceEntry(day,'b6');""",
            ),
            (
                "      const view=turnView(i),candidates=fungiCandidates(view),decision=chooseFungiAction(view);",
                """      let view=turnView(i),decision=chooseFungiAction(view);
      if(i===1&&process.env.HOLD_ONE==='yes'&&decision.kind==='cast'&&decision.spell==='Healing Word'&&
         waitOne(day,ids.indexOf(decision.target),'b6'))frame.heldWord=true;
      if(frame.heldWord){
        view={...view,spells:view.spells.filter(d=>d.name!=='Healing Word')};
        decision=chooseFungiAction(view);
      }
      const candidates=fungiCandidates(view);""",
            ),
        ],
    )


def make(base, out):
    out.mkdir(exist_ok=True, parents=True)
    codes = json.loads((base / "engines/1B/manifest.json").read_bytes())
    active = {}
    for role in ("reference", "regular", "translation"):
        origin = base / "engines" / "1B" / codes[role][1]
        files = opened(origin)
        patch(files)
        active[role] = seal(out, files).name
    return active


def script():
    body = old.driver().decode().split("// One immutable case")[0]
    text = body.replace(
        "  result.selection=",
        """  const diary=await load('adventure/turn_tape');
  result.turnLedger=diary.observe(t.day);
  result.deferred=diary.exception(t.day)??null;
  result.selection=""",
    )
    return (
        text
        + """
process.env.ADVENTURE_RESERVE='two';
for(const {where,...input} of JSON.parse(raw)){
  process.env.HOLD_ONE='no';
  const current=await runCave(input);
  let later=null;
  if(current.paid.some(([at,index,spells])=>spells.some(t=>t[1]==='Healing Word'))){
    process.env.HOLD_ONE='yes';
    later=await runCave(input);
    if(!later.deferred){
      assert.equal(later.tape,current.tape);
      later=null;
    }
  }
  writeFileSync(where,gzipSync(JSON.stringify({input,current,later,edition:folder.split('/').at(-1),rankEligible:false})),{flag:'wx'});
}
"""
    )


def jobs():
    return old.queries("1B")


def run(base, root, n, limit):
    require(
        not root.resolve().is_relative_to(old.ROOT.resolve()) and 1 <= n <= 16,
        "external",
    )
    where = root / "fungi"
    codes = make(base, where)
    js = where / "observe.mjs"
    if not js.exists():
        js.write_text(script())
    require(js.read_text() == script(), "different observer")
    tasks = []
    for key, code in codes.items():
        requests = []
        for q in jobs():
            if q["key"] != key:
                continue
            p = where / (digest(q) + ".gz")
            if p.exists():
                require(old.readout(where, q)["edition"] == code, "old branch")
            else:
                requests.append(dict(q, where=str(p) + ".raw"))
        if limit:
            requests = requests[:limit]
        tasks.extend((i, code, requests[i : i + 5]) for i in range(0, len(requests), 5))

    def worker(task):
        _, h, qs = task
        res = subprocess.run(
            ["node", "--v8-pool-size=1", str(js), str(where / h), "1B", json.dumps(qs)],
            timeout=300,
            check=False,
            capture_output=True,
            env=os.environ
            | {
                "DRAW_RULE": "separate",
                "DRAW_CHECK": "clean",
                "UV_THREADPOOL_SIZE": "1",
            },
        )
        if res.returncode:
            raise ValueError((qs[0], res.stderr.decode()[:1627]))
        for q in qs:
            p = Path(q["where"])
            p.rename(p.with_suffix(""))
        return len(qs)

    count = 0
    with ThreadPoolExecutor(max_workers=n) as pool:
        futures = [pool.submit(worker, t) for t in sorted(tasks)]
        for job in futures:
            try:
                count += job.result()
            except Exception:
                for j in futures:
                    j.cancel()
                raise
            if count % 200 == 0:
                print("b6", count, flush=True)
    print("cave complete", count, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
