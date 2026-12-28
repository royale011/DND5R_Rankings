"""2E action ordering: centralise the safe join inside the common marching controller."""

import sys
import time
from pathlib import Path

import branch
import ledger
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

HERE = branch.HERE
edit = branch.edit


def setup(cache, folder):
    setup = play.read(folder / "setup.json")["doors"]
    base = folder / "programs" / setup["unit"]
    f = opened(base)
    f["route.mjs"] = (
        (HERE / "route.mjs").read_bytes().replace(b"'./rewind.mjs'", b"'./entry-rewind.mjs'")
    )
    f["identity.mjs"] = (HERE / "identity.mjs").read_bytes()
    e = "doomvault_approach_policy.mjs"
    s = f[e].decode()
    s = edit(
        s,
        "function march(p,path,group=party,onArrival=()=>null){",
        "function march(p,path,group=party,onArrival=()=>null,early=false){",
    )
    s = edit(
        s,
        "      if(i<0||i===path.length-1)return null;",
        """      if(i<0||i===path.length-1)return null;
      if(early&&id==='wizard'&&i===0&&tries===0){
         const now=v.attempts.find(is('dash'));
         if(now)return now;
      }""",
    )
    s = edit(
        s,
        "  if(!march(p,['area33','area34','shard-middle','area35']))return 'shard cavern';",
        """  if(!passage(pre=>march(p,['area33','area34','shard-middle','area35'],party,()=>null,pre),options))return 'shard cavern';""",
    )
    f[e] = b"import {passage} from './route.mjs';\n" + s.encode()
    f["choice.mjs"] += b"\nexport const state=()=>structuredClone(run);\n"
    unit = seal(folder / "programs", f)
    observer = (cache / "observers/doors.mjs").read_text().split("const delta=await load(")[0]
    require(checksum(cache / "observers/doors.mjs") == setup["driver"], "different observations")
    observer = edit(
        observer,
        " const start={at:p.result()",
        " const logIndex=day.session.totals().events;const start={at:p.result()",
    )
    observer = edit(
        observer,
        " const r=day.result(),audit=day.session.audit();",
        """ const info=endRoute();
 function render(audit,start){
 const r=day.result();""",
    )
    observer = edit(
        observer,
        "stamp:hash(audit),rankEligible:false};",
        """stamp:hash(audit),rankEligible:false};
 }
 const live=day.session.audit();
 const actual=render(live,start);
 let other=null;
 if(info.prefix){
    const n=info.prefix.length;
    assert(n<=logIndex);
    const logs=roots().find(([key])=>key==='session')[1][13];
    assert.equal(logs.length,live.length);
    for(let i=0;i<n;i++)logs[i]=info.prefix[i];
    try{
      const revised=day.session.audit();
      other=render(revised,{...start,log:hash(revised.slice(0,logIndex))});
    }finally{
      for(let i=0;i<n;i++)logs[i]=live[i];
    }
 }
 return {actual,other,proof:info.receipt};""",
    )
    (folder / "visit.mjs").write_text(observer + (HERE / "visit.inc").read_text())
    (folder / "visit.json").write_bytes(encode({"version": unit.name}))
    print("route", unit.name, flush=True)


def run(folder, out, ids, mode="forward", debug=False, workers=16):
    ledger.check_space(out)
    out.mkdir(parents=True)
    version = play.read(folder / "visit.json")["version"]
    root = folder / "programs" / version
    verify_bundle(root, version)
    rows, original = review.index(review.load(review.DEST))
    jobs = []
    for i in ids:
        q = rows[i]["request"]
        require(rows[i]["day"] == "doors", "different controller")
        args = encode([{"q": q, "mode": mode, "file": str(out / (str(i) + ".gz"))}]).decode()
        jobs.append(
            Job(
                str(i),
                ["node", "--v8-pool-size=1", str(folder / "visit.mjs"), str(root), args],
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "UV_THREADPOOL_SIZE": "1",
                    "REJOIN_DEBUG": "1" if debug else "",
                },
                timeout=210,
            )
        )
    start = time.perf_counter()
    runs = run_jobs(jobs, workers)
    seconds = time.perf_counter() - start
    records = []
    for i, r in zip(ids, runs, strict=True):
        if r.error or r.timed_out or r.exitcode or r.stdout_truncated:
            raise ValueError((i, r.stderr.decode()[-1150:]))
        if debug and r.stderr:
            print(i, r.stderr.decode()[:350], flush=True)
        data = play.data(out / (str(i) + ".gz"))
        require(
            data["normal"]["record"]["q"] == rows[i]["request"]
            and digest(data["normal"]["record"]) == original[i, "parent", 0][3]
            and data["normal"]["journal"] == original[i, "parent", 0][1],
            ("nonmatching original", i),
        )
        records.append(
            [i, r.elapsed, digest(data["normal"]), digest(data["earlier"]), data["proof"]]
        )
    rec = {
        "mode": mode,
        "items": records,
        "rankEligible": False,
        "version": version,
        "seconds": seconds,
    }
    (out / "result.json").write_bytes(encode(rec))
    print(
        out.name,
        round(seconds, 3),
        len(records),
        sum(bool(r[-1] and r[-1]["same"]) for r in records),
        sum(r[2] != r[3] for r in records),
        flush=True,
    )


if __name__ == "__main__":
    setup(*map(Path, sys.argv[1:3]))
