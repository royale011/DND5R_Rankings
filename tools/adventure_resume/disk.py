"""One durable, versioned frame per initial condition; fail closed on other inputs."""

import json
import sys
import time
from pathlib import Path

import branch
import ledger
import library
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

HERE = branch.HERE
edit = branch.edit


def source(cache, k):
    s = branch.script(cache, k).split("for (const test of JSON.parse(raw))")[0]
    s = edit(
        s,
        " const day=make();",
        """ const day=make();
 const data=registry(recovery.roots);
 if(meter.source){
   const init=performance.now();
   const packet=readPart(meter.source.file,meter.params,meter.source.address);
   const edge=data.restore(packet,recovery.hydrate);
   if(meter.verify)assert.deepEqual(data.pack(edge),packet);
   day.session.resumeCaches();
   recovery.refreshFacts(recovery.roots().find(([k])=>k==='information')[1][1].ledger);
   assert.equal(day.session.totals().events,edge.before);
   assert.equal(day.session.now,edge.at);
   Object.assign(meter,{reading:true,pos:0,...edge,edge});
   meter.duration=performance.now()-init;
 }""",
    )
    s = edit(
        s,
        "const ready=performance.now(),snapshot=recovery.save();",
        "const ready=performance.now(),snapshot=null;",
    )
    s = edit(
        s,
        "cost:performance.now()-ready};",
        """cost:performance.now()-ready};
           const frame={...meter.edge,prior:{mode:'parent',tests:[]},script:meter.script.slice(0,at)};
           assert.equal(meter.offset??offset,0,'only first declared branch');
           const payload=data.pack(frame);
           meter.parcel=writePart(meter.paramsFile,meter.params,payload);
           meter.duration=performance.now()-ready;""",
    )
    tail = (
        (HERE / "disk.inc")
        .read_text()
        .replace("script:[],params,", 'script:[],paramsFile:folder+"/frame.z",params,')
    )
    return s + tail


def build(cache, world):
    ledger.check_space(world, 1 << 28)
    world.mkdir(parents=True, exist_ok=True)
    root = world / "programs"
    root.mkdir(exist_ok=True)
    (world / "parcel.mjs").write_bytes((HERE / "parcel.mjs").read_bytes())
    (world / "packing.mjs").write_bytes((HERE / "packing.mjs").read_bytes())
    setup = {}
    for k in ("2E", "doors"):
        rows, _ = library.validate(cache, k, branch.CACHE)
        orig = {s["unit"] for s in rows if s["day"] == k}
        require(len(orig) == 1, "other actors")
        prog = branch.prepare(cache / orig.pop(), root, True)
        probe = world / (k + ".mjs")
        probe.write_text(source(cache, k))
        setup[k] = {
            "unit": prog.name,
            "observer": checksum(probe),
            "code": checksum(world / "parcel.mjs"),
            "layout": checksum(world / "packing.mjs"),
        }
    (world / "setup.json").write_bytes(encode(setup))
    print(setup, flush=True)


def validate_program(world, slot, k):
    verify_bundle(world / "programs" / slot["unit"], slot["unit"])
    require(
        checksum(world / (k + ".mjs")) == slot["observer"]
        and checksum(world / "parcel.mjs") == slot["code"]
        and checksum(world / "packing.mjs") == slot["layout"],
        "stale driver",
    )


def run(world, dest, ids, mode="parent", archive=None, verify=True, workers=16):
    ledger.check_space(dest, 1 << 29)
    dest.mkdir(parents=True)
    rows, prior = review.index(review.load(review.DEST))
    setup = play.read(world / "setup.json")
    for k, slot in setup.items():
        validate_program(world, slot, k)
    t = time.monotonic()
    sources = {}
    if archive:
        info = play.read(archive / "index.json")
        require(
            info["setup"] == setup and info["mode"] == "parent" and not info["bad"], "invalid bank"
        )
        sources = {
            i: {"file": str(archive / str(i) / "frame.z"), "address": item["packet"]["address"]}
            for i, s, item in info["items"]
        }
    else:
        require(mode == "parent", "missing anchor")
    jobs = []
    for i in ids:
        p = dest / str(i)
        p.mkdir()
        k = rows[i]["day"]
        require(not archive or i in sources, "missing input")
        message = {
            "q": rows[i]["request"],
            "mode": mode,
            "source": sources.get(i),
            "meta": setup[k],
            "verify": verify,
            "folder": str(p),
        }
        args = [
            "node",
            "--v8-pool-size=1",
            str(world / (k + ".mjs")),
            str(world / "programs" / setup[k]["unit"]),
            encode([message]).decode(),
        ]
        jobs.append(
            Job(
                str(i),
                args,
                env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                timeout=210,
            )
        )
    results = run_jobs(jobs, workers)
    wall = time.monotonic() - t
    out = []
    bad = []
    for i, r in zip(ids, results, strict=True):
        if r.exitcode or r.error or r.stdout_truncated or r.timed_out:
            bad.append([i, r.stderr.decode(errors="replace")[:1024]])
            continue
        item = json.loads(r.stdout)
        data = play.data(dest / str(i) / "result.gz")
        sign, j, _v, _record = prior[i, mode, 0]
        observed = [ledger.identify(data), digest(data["journal"])]
        if observed != [sign, digest(j)]:
            bad.append([i, observed])
        item["returned"] = observed
        out.append([i, r.elapsed, item])
    result = {
        "wall": wall,
        "mode": mode,
        "setup": setup,
        "items": out,
        "bad": bad,
        "rankEligible": False,
        "verify": verify,
        "workers": workers,
    }
    (dest / "index.json").write_bytes(encode(result))
    print(mode, len(out), len(bad), round(wall, 4), str(bad[:1])[:780], flush=True)
    require(not bad, "unknown state, refuse reuse")


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:3]))
