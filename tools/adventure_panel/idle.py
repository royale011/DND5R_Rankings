"""Skip only empty polling ticks in the reviewed T5 receipt program."""

import json
import sys
from pathlib import Path

from milestones import replace

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs

EXPECTED = "0a34795f532a1001d09366b267f8a3f4eadcece6f3743599545a512bd9de7e3d"


def prepare(root, prior):
    require(prior["program"] == EXPECTED, "timed variant is not audited")
    child = opened(root / prior["program"])
    cfg = json.loads(child["column.json"])
    core = opened(root / cfg["parent"])
    # Only this version has no deadline-dependent observations beyond queued
    # events. Keep this clock with the scheduler, off the actor's view.
    q = "session.mjs"
    core[q] = replace(
        core[q].decode(),
        "  nextEvent() {",
        "  nextWake(){ return this.#soon(); }\n  nextEvent() {",
    ).encode()
    cfg["parent"] = seal(root, core).name
    child["column.json"] = encode(cfg)
    q = "evacuation_column_policy.mjs"
    program = child[q].decode()
    program = replace(
        program, "poll=18,...policy", "poll=18,prune=false,meter=null,...policy"
    )
    # Preserve the grid when an event arrives between polls. Never wait an
    # extra 18 seconds after an event that lands exactly on a poll.
    program = replace(
        program,
        "for(let t=a.session.now;t<end;t=Math.min(t+poll,end)){",
        """let step=poll;
  for(let t=a.session.now;t<end;t=Math.min(t+step,end)){
    step=poll;
    if(meter)meter.visits++;""",
    )
    program = replace(
        program,
        "  }\n  a.advance(end);",
        """    if(prune&&!window){
      const wake=Math.min(end,a.session.nextWake(),
         ...[...busy.values()].filter(x=>x>t),
         ...ids.map(id=>a.session.nextOwnTurnAt(id)).filter(x=>x>t));
      step=Math.max(1,Math.ceil((wake-t)/poll))*poll;
      if(meter)meter.skipped+=step/poll-1;
    }
  }
  a.advance(end);""",
    )
    child[q] = program.encode()
    q = "continuity_column.mjs"
    program = child[q].decode()
    program = replace(
        program,
        "function replay(q) {",
        "function replay(q,prune) {\n  const meter={visits:0,skipped:0};",
    )
    program = replace(
        program,
        "driveColumn(e,{terms:term,until:t+q.seconds});",
        """const startTime=performance.now();
  driveColumn(e,{terms:term,until:t+q.seconds,prune,meter});
  meter.ms=performance.now()-startTime;""",
    )
    program = replace(
        program,
        "return {q,order,t,price,paid,delivered,guards,",
        """return {meter,events:history.length,
    log:createHash('sha256').update(JSON.stringify([a.session.verificationHeader(),history,r])).digest('hex'),
    q,order,t,price,paid,delivered,guards,""",
    )
    program = replace(
        program,
        "for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(replay(q)));",
        """const [q,fastFirst]=JSON.parse(process.argv[2]);
const results=[fastFirst,!fastFirst].map(quick=>replay(q,quick));
const [slow,fast]=fastFirst?results.reverse():results;
const {meter:a,...one}=slow,{meter:b,...two}=fast;
assert.deepEqual(one,two);
assert.equal(a.visits,b.visits+b.skipped);
console.log(JSON.stringify({one,a,b,fastFirst}));""",
    )
    child[q] = program.encode()
    return seal(root, child)


def benchmark(root, out, workers):
    prior = json.loads((root / "delivery.json").read_bytes())
    run = prepare(root, prior)
    tests = prior["observed"]
    require(
        len(tests) == 20 and [v["q"]["seed"] for v in tests] == [21, 22, 23, 24] * 5,
        "wrong cases",
    )
    jobs = [
        Job(
            str(i),
            [
                "node",
                "--v8-pool-size=1",
                str(run / "continuity_column.mjs"),
                json.dumps([v["q"], bool(i % 4 >= 2)]),
            ],
            timeout=900,
        )
        for i, v in enumerate(tests)
    ]
    records = []
    for r in run_jobs(jobs, workers):
        require(
            not r.timed_out and not r.error and not r.exitcode,
            r.stderr.decode(errors="replace")[-510:],
        )
        v = json.loads(r.stdout)
        detail = v.pop("one")
        log = detail.pop("log")
        n = detail.pop("events")
        require(detail == tests[int(r.key)], "different uninstrumented arrival")
        records.append(dict(i=int(r.key), log=log, events=n, **v))
    out.write_bytes(
        encode(
            {
                "parent": prior["program"],
                "program": run.name,
                "rows": sorted(records, key=lambda v: v["i"]),
                "rankEligible": False,
            }
        )
    )
    print(
        len(records),
        sum(r["b"]["skipped"] for r in records),
        sum(r["a"]["visits"] for r in records),
        flush=True,
    )


if __name__ == "__main__":
    benchmark(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
