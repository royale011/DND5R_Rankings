"""A controlled extension of the original two-road trip. Recheck all actions after a change."""

import sys
import time
from collections import Counter
from pathlib import Path

import branch
import ledger
import library
import play
import review

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, physical_cpus, run_jobs
from strength.storage import checksum

HERE = Path(__file__).resolve().parent
edit = branch.edit
MODES = ("parent", "orders", "fixed", "team")
STYLES = ("original", "end", "early", "reach")


def safety(dst):
    ledger.check_space(dst, 1 << 30)
    require(
        dst.resolve().is_relative_to(Path("/tmp")) and len(physical_cpus()) == 16,
        "external Linux trial with 16 physical cores",
    )


def prepare(cache, out):
    safety(out)
    rows, _ = library.validate(cache, "3A", branch.CACHE)
    (source,) = {r["unit"] for r in rows if r["day"] == "3A"}
    out.mkdir()
    materials = opened(cache / source)
    decision = "adventure/choice.mjs"
    text = edit(
        materials[decision].decode(),
        "t.actor.hp === 0 && !t.actor.dead",
        "t.actor.hp >= 0 && !t.actor.dead",
    )
    # Original spending limit is a player preference, not the rules ceiling.
    materials[decision] = (text + (HERE / "aid.inc").read_text()).encode()
    path = "adventure/steading_turns.mjs"
    code = materials[path].decode()
    code = edit(
        code,
        "  const v=view(i,true);let choice=delta.light(v,chooseSteading(v));",
        (HERE / "travel.inc").read_text(),
    )
    code = edit(
        code,
        "delta.payLight(own,healAmount,r,target,visible(r,target)&&near(r,target,60)",
        "delta.payLight(own,healAmount,r,target,(r===target||visible(r,target))&&near(r,target,60)",
    )
    code = edit(
        code,
        " function pcTurn(_,i){const r=pcs[i]",
        """ function pcTurn(ctx,i){
    const actor=pcs[i];
    const was=actor.xy.slice();
    const result=regular(ctx,i);
    if(actor.id==='warlock'&&!interrupted(actor)&&!frame.bonus&&actor.actor.bonus&&!gaps.size&&
       actor.xy.some((x,j)=>x!==was[j])){
       const offer=delta.alternative(view(i,true),{kind:'after'},'after');
       if(offer)bonusAction(actor,offer);
    }
    return result;
 }
 function regular(_,i){const r=pcs[i]""",
    )
    materials[path] = code.encode()
    geom = "adventure/steading_geometry.mjs"
    cold = seal(out, materials)
    candidate = dict(materials)
    mapped = edit(
        materials[geom].decode(),
        " function route(from,to,allow=()=>true){",
        (HERE / "roadmap.inc").read_text(),
    )
    candidate[geom] = (
        "import verify from 'node:assert/strict';\nexport const mapStats={newRoute:0,reuse:0};\n"
        + mapped
    ).encode()
    warm = seal(out, candidate)
    driver = (cache / "observers/3A.mjs").read_text()
    driver = edit(
        driver,
        "const [folder,raw]=process.argv.slice(2), job=JSON.parse(raw)[0],spec=job.q;",
        "const [folder,raw]=process.argv.slice(2),batch=JSON.parse(raw); let job=batch[0],spec=job.q;",
    )
    driver = edit(
        driver,
        "send(job.file,{q:spec,record,proof,journal:delta.close()});",
        """const checks=history.filter(v=>['approach patient','Healing Light'].includes(v.action));
send(job.file,{q:spec,record,proof,journal:delta.close(),probe:delta.witness(),checks});""",
    )
    driver = (
        driver[: driver.index("const start=performance.now();")]
        + """
const {waiting}=await load('idle');
const {mapStats}=await load('steading_geometry');
advance(4530);
let spans;
if(job.skip)spans=waiting(t,plan,advance,splitAt,{shadow:false,verify:true});
else advance(splitAt);
assert.equal(now(),splitAt);
const fork=batch.length===2;
const restore=fork?checkpoint(plan):null;
const reset=fork?delta.forward():null;
const events=t.session.audit().length;
finish(spec);
if(fork){
  const next=batch[1],side=next.q.q.scenario.variant;
  assert.equal(job.mode,next.mode);
  assert.notEqual(scenario.variant,side);
  const approved=structuredClone(spec);
  approved.q.scenario.variant=approved.q.window=side;
  assert.deepEqual(approved,next.q);
  job=next;
  mark=undefined;
  restore(side);reset();
  assert.equal(now(),splitAt);
  finish(job.q);
}
console.log(JSON.stringify({...mapStats,branches:batch.length,events:fork?events:0,merged:spans?.merged??0}));
"""
    )
    (out / "read.mjs").write_text(driver)
    result = {
        "source": source,
        "cold": cold.name,
        "warm": warm.name,
        "driver": checksum(out / "read.mjs"),
    }
    (out / "spec.json").write_bytes(encode(result))
    return result


def invoke(cache, home, stage, style, mode, small=False):
    require(
        mode in MODES
        and style in STYLES
        and stage in ("cold", "paired", "reverse", "checked", "plain", "mapped"),
        "unknown policy",
    )
    rows, _ = library.validate(cache, "3A", branch.CACHE)
    start = time.perf_counter()
    ids = [i for i, r in enumerate(rows) if r["day"] == "3A"]
    require(len(ids) == 32, "different cases")
    if small:
        ids = ids[:2] + ids[-2:]
    if stage == "reverse":
        ids.reverse()
    pack = play.read(home / "spec.json")
    direct = stage in ("cold", "plain")
    source = home / pack["cold" if direct else "warm"]
    verify_bundle(source, source.name)
    require(checksum(home / "read.mjs") == pack["driver"], "driver mismatch")
    out = home / (style + "-" + mode + "-" + stage + ("-test" if small else ""))
    safety(out)
    out.mkdir()
    size = 1 if direct or stage == "mapped" else 2
    jobs = []
    for n in range(0, len(ids), size):
        units = [
            {
                "q": rows[i]["request"],
                "file": str(out / f"{i}.gz"),
                "mode": mode,
                "skip": stage != "plain",
            }
            for i in ids[n : n + size]
        ]
        args = [
            "node",
            "--v8-pool-size=1",
            str(home / "read.mjs"),
            str(source),
            encode(units).decode(),
        ]
        jobs.append(
            Job(
                str(n),
                args,
                timeout=270,
                env={
                    "DRAW_RULE": "separate",
                    "DRAW_CHECK": "clean",
                    "CARE_SCOPE": style,
                    "CHECK_MAP": "yes" if stage == "checked" else "no",
                    "UV_THREADPOOL_SIZE": "1",
                },
            )
        )
    ready = time.perf_counter()
    replies = run_jobs(jobs, 16)
    seconds = time.perf_counter() - ready
    counts = Counter()
    import json

    for result in replies:
        require(
            not result.timed_out and not result.exitcode and not result.error,
            (result.key, result.stderr.decode(errors="replace")[-1400:]),
        )
        counts.update(json.loads(result.stdout))
    _, gold = review.index(review.load(review.DEST))
    traces = []
    for i in sorted(ids):
        raw = play.data(out / f"{i}.gz")
        require(
            rows[i]["request"] == raw["q"] and raw["journal"]["mode"] == mode,
            "identity",
        )
        previous = {k: v for k, v in raw.items() if k not in ("checks", "probe")}
        h, j, *_ = gold[i, mode, 0]
        if style == "original" or mode in ("parent", "orders"):
            require(
                ledger.identify(previous) == h and previous["journal"] == j,
                ("changed parent", i, mode),
            )
        if stage != "cold":
            prior = (
                home
                / (style + "-" + mode + "-cold" + ("-test" if small else ""))
                / f"{i}.gz"
            )
            require(play.data(prior) == raw, ("unequal", i, mode, stage))
        traces.append(
            [i, digest(raw), ledger.identify(previous), digest(raw["journal"])]
        )
    info = {
        "time": seconds,
        "wall": time.perf_counter() - start,
        "totals": counts,
        "cpuJobs": sum(s.elapsed for s in replies),
        "digest": digest(traces),
        "rankEligible": False,
    }
    (out / "results.json").write_bytes(encode(info))
    print(style, mode, stage, round(seconds, 3), dict(counts), flush=True)


if __name__ == "__main__":
    f, d = map(Path, sys.argv[1:3])
    if sys.argv[3] == "setup":
        print(prepare(f, d), flush=True)
    else:
        invoke(f, d, *sys.argv[3:6], small=len(sys.argv) > 6)
