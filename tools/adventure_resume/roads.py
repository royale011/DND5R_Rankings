"""Do different suggested deployments produce exactly the same live orders?"""

import json
import sys
import time
from pathlib import Path

import branch
import ledger
import library
import matrix
import play
import resolve
import review

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

edit = branch.edit


def program(cache):
    script = (cache / "observers/3A.mjs").read_text()
    script = edit(
        script,
        "const decision=delta.post(p,spec.plan);",
        """// Each plan receives only the guide and its own members' views.
const plans=JSON.parse(raw);
const promoted=[];
for(const item of plans){
   assert.equal(item.mode,job.mode);
   assert.deepEqual({...item.q,plan:spec.plan,q:{...item.q.q,map:spec.q.map}},spec);
   assert.equal(item.q.plan,item.q.q.map);
   delta.begin(job.mode,seed,12);
   const answer=delta.post(p,item.q.plan);
   const request=delta.close();
   promoted.push([answer,request]);
}
const decision=promoted[0][0];
assert(promoted.every(([answer,query])=>answer===decision && query.tests.length===1 && query.paid.length===0 && query.remaining===12));
delta.begin(job.mode,seed,12);
assert.equal(delta.post(p,spec.plan),decision);""",
    )
    script = edit(
        script,
        "send(job.file,{q:spec,record,proof,journal:delta.close()});",
        """const status=delta.close();
for(let index=0;index<plans.length;index++){
  const plan=plans[index],initial=promoted[index][1];
  const tests=[...initial.tests,...status.tests.slice(1)];
  const first={};
  for(const mode of delta.modes){
    const i=tests.findIndex(t=>t[3][mode]!==t[3][job.mode]);
    if(i>=0)first[mode]=i;
  }
  send(plan.file,{q:plan.q,record:{...record,spec:plan.q},proof,journal:{...status,tests,first}});
}""",
    )
    return script


def paired(a, b):
    if a["day"] != "3A" or b["day"] != "3A" or a["unit"] != b["unit"] or a["helper"] != b["helper"]:
        return False
    x, y = a["request"], b["request"]
    if (
        x["plan"] != x["q"]["map"]
        or y["plan"] != y["q"]["map"]
        or {x["plan"], y["plan"]} != {"rotate", "posts"}
    ):
        return False
    return x == {**y, "plan": x["plan"], "q": {**y["q"], "map": x["q"]["map"]}}


def run(cache, folder, fold, reverse):
    ledger.check_space(folder)
    folder.mkdir(parents=True)
    start = time.monotonic()
    rows, index = library.validate(cache, "3A", branch.CACHE)
    fresh, stored = ledger.plan(rows, "3A", "team", index, ledger.PAIR)
    parent = {(i, f): m for i, _, f, m, h in stored}
    # Check the already witnessed public contact on both sides before
    # submitting the independent proposals to the controller again.
    bank = cache / "saved" / "3A" / "bank"
    contacts = {}
    for i, m, f in fresh:
        g, offset, size, h = index[i, "orders"]
        import gzip
        from hashlib import sha256

        with (bank / "orders.bin").open("rb") as stream:
            stream.seek(offset)
            buf = stream.read(size)
        require(sha256(buf).hexdigest() == h, "old receipt")
        prior = json.loads(gzip.decompress(buf))
        require(ledger.admit(prior, "orders", rows[i], "3A") == g, "wrong prelude")
        initial = prior["journal"]["tests"][0]
        require(
            initial[0] == "cover-two-roads"
            and initial[1] == 3630
            and initial[2]["knows"]
            and initial[2]["pool"] == 12
            and initial[3]["orders"] == initial[3]["team"] == "posts",
            "unconfirmed handoff",
        )
        contacts[i] = [
            initial[:3],
            initial[3]["team"],
            prior["record"]["message"],
            prior["record"]["moves"],
        ]
    pools = []
    for i in reversed(contacts) if reverse else contacts:
        other = next(
            (
                group
                for group in pools
                if fold
                and len(group) == 1
                and paired(rows[group[0]], rows[i])
                and contacts[group[0]] == contacts[i]
            ),
            None,
        )
        if other is None:
            pools.append([i])
        else:
            other.append(i)
    script = folder / "watch.mjs"
    script.write_text(program(cache))
    jobs = []
    for ids in pools:
        unit = cache / rows[ids[0]]["unit"]
        batch = [
            {"mode": "team", "q": rows[i]["request"], "file": str(folder / (str(i) + ".gz"))}
            for i in ids
        ]
        jobs.append(
            Job(
                str(ids[0]),
                ["node", "--v8-pool-size=1", str(script), str(unit), encode(batch).decode()],
                timeout=180,
                env={"DRAW_RULE": "separate", "DRAW_CHECK": "clean", "UV_THREADPOOL_SIZE": "1"},
            )
        )
    records = run_jobs(jobs, 16)
    for r in records:
        require(
            not (r.timed_out or r.error or r.exitcode or r.stdout_truncated),
            r.stderr.decode()[:560],
        )
    results = []
    for i, m, f in matrix.tests(rows, "3A", "team"):
        row = (
            resolve.restore(bank, index, rows[i], i, m, parent[i, f], "3A")
            if (i, f) in parent
            else play.data(folder / (str(i) + ".gz"))
        )
        results.append([i, ledger.identify(row), digest(row["journal"])])
    wall = time.monotonic() - start
    proof = review.index(review.load(review.DEST))[1]
    require(
        len(results) == 32
        and all(
            h == proof[i, "team", 0][0] and j == digest(proof[i, "team", 0][1])
            for i, h, j in results
        ),
        "asymmetric assignments",
    )
    summary = {
        "pools": pools,
        "fold": fold,
        "reverse": reverse,
        "returns": results,
        "wall": wall,
        "cpu": sum(r.elapsed for r in records),
        "rankEligible": False,
    }
    (folder / "receipt.json").write_bytes(encode(summary))
    print(folder.name, len(jobs), round(wall, 4), round(summary["cpu"], 3), flush=True)


if __name__ == "__main__":
    loc, dest = map(Path, sys.argv[1:3])
    for i, fold in enumerate((False, True, True, False)):
        run(loc, dest / str(i), fold, i >= 2)
