"""Geometry sharing on the historical bay episode, including scoped observations."""

import base64
import gzip
import json
import sys
import time
from pathlib import Path

import cove
import entire
from junction import edit, safety

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum


def build(old, dst):
    safety(dst)
    dst.mkdir()
    main, backend = cove.build(old, dst)
    source = opened(main)
    fire = source["storm_fire.mjs"].decode()
    fire = edit(
        fire,
        "  function plan(origin,rank,caster,kitchenOpen){",
        """  // Water already applied, the caster, cover through the kitchen,
  // and current exposure are checked on every quote and actual use.
  const corners=new Map(patches.map(p=>[p,vertices(p.box)]));
  const volume=new Map();
  function plan(origin,rank,caster,kitchenOpen){""",
    )
    fire = edit(
        fire,
        """      const vs=vertices(p.box),blocked=[...new Set(vs.map(v=>cover(point,v,kitchenOpen)).filter(Boolean))];
      const contained=vs.every(v=>within(v,cube));""",
        """      const vs=corners.get(p);
      const k=JSON.stringify([origin,rank,kitchenOpen,p.id]);
      if(!volume.has(k))volume.set(k,{
        contained:vs.every(v=>within(v,cube)),
        rays:[...new Set(vs.map(v=>cover(point,v,kitchenOpen)).filter(Boolean))]
      });
      const {contained,rays}=volume.get(k),blocked=rays.slice();""",
    )
    source["storm_fire.mjs"] = fire.encode()
    world = source["storm.mjs"].decode()
    world = edit(
        world,
        "  const link=(from,to)=>links.find(e=>e.from===from&&e.to===to);",
        """  const routes=new Map();
  for(const path of links){
    if(!routes.has(path.from))routes.set(path.from,new Map());
    const next=routes.get(path.from);
    if(!next.has(path.to))next.set(path.to,path);
  }
  const link=(from,to)=>routes.get(from)?.get(to);""",
    )
    world = edit(
        world,
        "  const distance=(a,b)=>Math.hypot(...coords[a].map((v,i)=>v-coords[b][i]));",
        """  for(const xyz of Object.values(coords))Object.freeze(xyz);
  Object.freeze(coords);
  const positions=new Map();
  function distance(a,b){
    if(!positions.has(a))positions.set(a,new Map());
    const table=positions.get(a);
    if(!table.has(b))table.set(b,Math.hypot(...coords[a].map((v,i)=>v-coords[b][i])));
    return table.get(b);
  }""",
    )
    # Preserve the public methods, including their complete return values.
    # Only the owner of this sealed policy can request a cheaper observation.
    for fn in ["runFire", "sceneTurn", "journey", "restAll"]:
        start = world.index("  function " + fn + "(")
        enter = world.index("(", start) + 1
        world = world[:enter] + "inspect=true," + world[enter:]
        end = world.index("return result();", enter)
        world = (
            world[:end]
            + "return inspect?result():quick();"
            + world[end + len("return result();") :]
        )
    world = edit(
        world,
        "    journey(pcIds,'fire-safe');return result();",
        "    journey(true,pcIds,'fire-safe');return result();",
    )
    world = edit(
        world,
        "  return Object.freeze({party,session,runFire,sceneTurn,journey,restAll,execute,result,morningSetup,",
        """  function quick(){
     const summary={at:clock(),nightAt,alarm,sensingGap};
     if(process.env.CHECK_BAY==='1'){
       const actual=result();
       for(const [k,value] of Object.entries(summary))check(actual[k]===value,'changed observation');
     }
     return summary;
  }
  return Object.freeze({party,session,runFire:(...a)=>runFire(true,...a),sceneTurn:(...a)=>sceneTurn(true,...a),
    journey:(...a)=>journey(true,...a),restAll:(...a)=>restAll(true,...a),execute,result,morningSetup,
    progress:Object.freeze({quick,runFire:(...a)=>runFire(false,...a),sceneTurn:(...a)=>sceneTurn(false,...a),
    journey:(...a)=>journey(false,...a),restAll:(...a)=>restAll(false,...a),workAftermath(){day.work();return quick();}}),""",
    )
    source["storm.mjs"] = world.encode()
    helper = source["storm_cove_policy.mjs"].decode()
    for n in ["sceneTurn", "journey", "runFire", "workAftermath", "restAll"]:
        require("s." + n + "(" in helper, "other controller")
        helper = helper.replace("s." + n + "(", "s.progress." + n + "(")
    helper = edit(
        helper, "night=s.result().nightAt;", "night=s.progress.quick().nightAt;"
    )
    helper = edit(
        helper,
        "const r=s.result();return r.at<night",
        "const r=s.progress.quick();return r.at<night",
    )
    source["storm_cove_policy.mjs"] = helper.encode()
    fresh = seal(dst, source)
    code = cove.witness(dst)
    return main, fresh, backend, code


def run(base, folder, ref, test, small=False):
    safety(folder)
    if test == "build":
        main, fast, backend, code = build(base, folder)
        (folder / "setup.json").write_bytes(
            encode([main.name, fast.name, backend.name, checksum(code)])
        )
        return
    p = folder / test
    p.mkdir()
    a, b, n, script = json.loads((folder / "setup.json").read_bytes())
    code = folder / "witness.mjs"
    require(
        checksum(code) == script
        and test
        in (
            "prior",
            "fast",
            "back",
            "check",
            "pilot",
            "pool",
            "pool-back",
            "pool-prior",
        ),
        "trial setup",
    )
    main = folder / (a if test in ("prior", "pool-prior") else b)
    native = folder / n
    for path in (main, native):
        verify_bundle(path, path.name)
    _, expected = entire.historical()
    target = json.loads((ref / "trial.json").read_bytes())
    qs = cove.cove.cases()
    require(len(qs) == len(expected) == len(target["events"]) == 1472, "missing source")
    ids = list(range(1472))
    if small:
        ids = ids[:4] + ids[-4:]
    if test in ("back", "pool-back"):
        ids.reverse()
    size = 92 if test.startswith("pool") else 4
    if size > 4:
        # Send the same JSON Lines bytes, under the 64-KiB stream limit.
        # Capture the two signed lines per request inside this child only.
        batch = p / "bundle.mjs"
        source = code.read_text()
        require(source.count("console.log(JSON.stringify(") == 2, "witness changed")
        batch.write_text(
            "import {gzipSync} from 'node:zlib';const buffer=[];\n"
            + source.replace(
                "console.log(JSON.stringify(", "buffer.push(JSON.stringify("
            )
            + "\nprocess.stdout.write(gzipSync(buffer.join('\\n'),{level:1}).toString('base64'));\n"
        )
        code = batch
    tasks = []
    for i in range(0, len(ids), size):
        packet = [qs[ix] for ix in ids[i : i + size]]
        tasks.append(
            Job(
                str(i),
                [
                    "node",
                    "--v8-pool-size=1",
                    str(code),
                    str(main),
                    encode(packet).decode(),
                    native.name,
                ],
                env={
                    "UV_THREADPOOL_SIZE": "1",
                    "CHECK_BAY": str(int(test in ("check", "pilot"))),
                },
                timeout=250,
            )
        )
    t = time.perf_counter()
    results = run_jobs(tasks, 16)
    elapsed = time.perf_counter() - t
    all_cases = []
    for r in results:
        require(
            not r.error
            and not r.exitcode
            and not r.timed_out
            and not r.stdout_truncated,
            (r.key, r.stderr.decode(errors="replace")[-820:]),
        )
        stream = (
            gzip.decompress(base64.b64decode(r.stdout, validate=True))
            if size > 4
            else r.stdout
        )
        data = list(map(json.loads, stream.splitlines()))
        require(len(data) == 2 * size, "lost day")
        for j in range(size):
            i = ids[int(r.key) + j]
            stamp, row = data[2 * j : 2 * j + 2]
            require(
                stamp == target["events"][i]
                and cove.cove.check(qs[i], row) == expected[i],
                ("different receipt", i),
            )
            all_cases.append((i, row))
    proof = digest([row for _, row in sorted(all_cases)])
    require(small or proof == target["result"], "outcome changed")
    evidence = {
        "mode": test,
        "seconds": elapsed,
        "calls": [r.elapsed for r in results],
        "index": digest(target["events"]),
        "actor": proof,
        "n": len(ids),
        "rankEligible": False,
    }
    print(test, elapsed, len(ids), proof[:14], flush=True)
    (p / "result.json").write_bytes(encode(evidence))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), sys.argv[4], sys.argv[4] == "pilot")
