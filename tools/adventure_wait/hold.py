"""A disjoint panel of fresh starts up to the branch deadline. No results used to tune a player."""

import hashlib
import json
import sys
from pathlib import Path

import compare
import quiet

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent


def unique(i):
    return int.from_bytes(
        hashlib.sha256(f"steading/held-out/wait/v1/{i}".encode()).digest()[:4], "big"
    )


def run(base, out, guided, count=8):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()) and 0 < count <= 16,
        "external trials",
    )
    engine = quiet.build(base, out)
    selected = compare.load(guided)
    seeds = [unique(i) for i in range(count)]
    require(
        len(set(seeds)) == len(seeds)
        and not set(seeds) & {v["spec"]["q"]["seed"] for v in selected},
        "duplicate draws",
    )
    script = out / "hold.mjs"
    start = quiet.driver(False).split("const start=performance.now();")[0]
    script.write_text(
        start
        + """const fast=process.argv[4]==='fast';
advance(4530);
let stats=null;
if(fast) {
 const {waiting}=await load('idle');
 stats=waiting(t,plan,advance,splitAt);
}else advance(splitAt);
const normalize=v=>JSON.stringify(v).replaceAll(folder.split('/').at(-1),'<program>');
const sample=[t.session.audit(),t.result(),reg.history,plan.active,t.day.hours,p.active(),party(),reg.pcs.map(r=>p.view(r.id))];
console.log(JSON.stringify([stats,createHash('sha256').update(normalize(sample)).digest('hex'),p.now()]));
"""
    )
    jobs = []
    for i, seed in enumerate(seeds):
        item = json.loads(encode(selected[2 * (i % 8)]["spec"]))
        item["q"]["seed"] = seed
        for mode, edition in (("direct", base), ("fast", engine)):
            jobs.append(
                Job(
                    str(seed) + mode,
                    ["node", "--v8-pool-size=1", str(script), str(edition), json.dumps(item), mode],
                    timeout=240,
                    env={"CONTACT_CONTROL": "continue"},
                )
            )
    group = run_jobs(jobs, 16)
    rows = []
    for seed, x, y in zip(seeds, group[::2], group[1::2], strict=True):
        for q in (x, y):
            require(
                not q.error and q.exitcode == 0 and not q.stdout_truncated,
                (q.key, q.stderr.decode(errors="replace")[-370:]),
            )
        a, b = [json.loads(q.stdout) for q in (x, y)]
        require(a[1:] == b[1:] and a[2] == 9509, (seed, a, b))
        rows.append([seed, b[0], b[1]])
    (out / "held.json").write_bytes(
        encode(
            {
                "inputs": seeds,
                "engine": engine.name,
                "driver": digest(script.read_text()),
                "results": rows,
                "rankEligible": False,
            }
        )
    )
    print([(k, s["merged"]) for k, s, h in rows], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
