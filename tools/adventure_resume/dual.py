"""Same team, two explicit rulers. Fallback to a separate run at the first decision difference."""

import json
import time
from itertools import batched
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

HERE = Path(__file__).resolve().parent
edit = branch.edit


def adapt(src):
    raw = opened(src)
    filename = "doomvault_approach.mjs"
    s = raw[filename].decode()
    require(s.count("meter(") == 8 and s.count("w.proposal.lane") == 3, "unreviewed geometry")
    for expr, limit in [
        ("id,point", 150),
        ("g,point", 20),
        ("id,at(subject)", 30),
        ("id,start", "null"),
        ("g,target", 20),
    ]:
        s = edit(
            s,
            "meter(" + expr + ")",
            "tracked(" + expr + "," + str(limit) + ")",
            3 if expr == "g,point" else 1,
        )
    # The only unchecked call is for the rendered, already-paid shot.
    require(s.count("meter(") == 1 and "coords(g),meter(g,aim)" in s, "other measurement use")
    s = edit(
        s,
        "  function options32(id){",
        """  const compare=grid(w.proposal.lane==='square'?'alternating':'square');
  const tracked=(id,point,limit)=>sameUse(meter(id,point),
    compare.distance(coords(id),place(point).xyz),limit);
  function options32(id){""",
    )
    raw[filename] = s.encode() + (HERE / "dual_guard.mjs").read_bytes()
    return seal(src.parent, raw)


def driver(source):
    script = source.read_text()
    script = edit(
        script,
        "for (const test of JSON.parse(raw)){",
        """const {checkBoth,stopBoth}=await load('doomvault_approach');
const {grid}=await load('grid_geometry');
function otherHistory(record,lane){
  const rule=grid(lane),q={...record.q,lane};
  const aims=record.aims.map(row=>{
    const output={...row};
    for(const key of ['targets','team','seen']){
      output[key]=row[key].map(triple=>{
        const copy=[...triple];
        assert.equal(grid(record.q.lane).distance(copy[2],row.center),copy[3]);
        copy[3]=rule.distance(copy[2],row.center);
        return copy;
      });
    }
    return output;
  });
  return {...record,q,aims};
}
for(const test of JSON.parse(raw)){
 checkBoth();
 const outcomes=new Map();""",
    )
    script = edit(
        script,
        "     send(folder+'/parent.gz',{...source.result,journal:{...j,mode}});",
        """     const inherited={...source.result,journal:{...j,mode}};
     send(folder+'/parent.gz',inherited);
     outcomes.set(mode,inherited);""",
    )
    script = edit(
        script,
        "   send(folder+'/'+mode+'.gz',result);",
        "   send(folder+'/'+mode+'.gz',result);outcomes.set(mode,result);",
    )
    script = edit(
        script,
        " const s=source?.edge??null;",
        """ const proof=stopBoth(),other=test.other;
 assert.equal(q.lane,'square');
 assert.deepEqual(other,{...q,lane:'alternating'});
 proof.separate=proof.changed||test.force;
 for(const mode of modes){
    const base=outcomes.get(mode);
    const result=proof.separate?runCase(other,mode,null):
      {...base,q:other,record:otherHistory(base.record,other.lane)};
    send(test.alt+'/'+mode+'.gz',result);
 }
 const s=source?.edge??null;""",
    )
    return edit(script, "JSON.stringify({rates,ms:", "JSON.stringify({proof,rates,ms:")


def run(home, folder, ids=range(244, 308), force=False):
    ledger.check_space(folder, 1 << 29)
    folder.mkdir()
    meta = play.read(home / "catalog.json")
    source = home / "trial.mjs"
    require(checksum(source) == meta["script"][1], "different driver")
    observer = folder / "compare.mjs"
    observer.write_text(driver(source))
    rows, _ = review.index(review.load(review.DEST))
    groups = []
    jobs = []
    for n, sel in enumerate(meta["catalog"]):
        unit = adapt(home / "programs" / sel["trial"])
        verify_bundle(unit, unit.name)
        for batch in batched(ids, 4):
            tasks = []
            for i in batch:
                require(i in range(244, 308), "unknown family")
                alt, primary = [folder / f"{n}-{z}" for z in (i, i + 64)]
                alt.mkdir()
                primary.mkdir()
                tasks.append(
                    {
                        "folder": str(primary),
                        "alt": str(alt),
                        "q": rows[i + 64]["request"],
                        "other": rows[i]["request"],
                        "modes": ["team", "parent"],
                        "resume": True,
                        "force": force,
                    }
                )
            groups.append((n, batch, unit.name))
            jobs.append(
                Job(
                    str(n) + "-" + str(batch[0]),
                    ["node", "--v8-pool-size=1", str(observer), str(unit), encode(tasks).decode()],
                    env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
                    timeout=340,
                )
            )
    begin = time.perf_counter()
    work = run_jobs(jobs, 16)
    wall = time.perf_counter() - begin
    evidence = []
    for (n, batch, version), r in zip(groups, work, strict=True):
        require(
            not (r.timed_out or r.error or r.exitcode or r.stdout_truncated),
            r.stderr.decode()[-900:],
        )
        for i, text in zip(batch, r.stdout.splitlines(), strict=True):
            receipt = json.loads(text)
            claims = []
            for z in (i, i + 64):
                for m in ("parent", "team"):
                    item = play.data(folder / f"{n}-{z}" / (m + ".gz"))
                    reference = play.data(home.parent / "six0" / f"{n}-{z}" / (m + ".gz"))
                    require(
                        item == reference,
                        (
                            "misaligned lane",
                            n,
                            z,
                            m,
                            [
                                k
                                for k in item["record"]
                                if item["record"][k] != reference["record"][k]
                            ],
                        ),
                    )
                    claims.append([ledger.identify(item), digest(item["journal"])])
            evidence.append([n, i, version, receipt["proof"], claims])
    report = {
        "force": force,
        "items": evidence,
        "seconds": wall,
        "driver": checksum(observer),
        "workers": 16,
        "rankEligible": False,
    }
    (folder / "index.json").write_bytes(encode(report))
    print(
        "dual", len(evidence), sum(x[3]["separate"] for x in evidence), round(wall, 3), flush=True
    )
